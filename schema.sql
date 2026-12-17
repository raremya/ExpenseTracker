-- Smart Expense Tracker - MySQL Schema
-- Compatible with MySQL 8.0+ / 9.x and MariaDB 10.4+

CREATE DATABASE IF NOT EXISTS smart_expense_tracker
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smart_expense_tracker;

-- 1. Users table
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email)
) ENGINE=InnoDB;

-- 2. Categories table (user_id is NULL for built-in default categories)
CREATE TABLE IF NOT EXISTS categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    category_name VARCHAR(100) NOT NULL,
    category_type ENUM('income', 'expense') NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_categories_user
        FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    INDEX idx_categories_user_type (user_id, category_type)
) ENGINE=InnoDB;

-- 3. Transactions table
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    category_id INT NOT NULL,
    transaction_type ENUM('income', 'expense') NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    description VARCHAR(255) NOT NULL DEFAULT '',
    transaction_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_transactions_user
        FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_transactions_category
        FOREIGN KEY (category_id) REFERENCES categories (category_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT chk_transactions_amount CHECK (amount > 0),
    INDEX idx_transactions_user_date (user_id, transaction_date),
    INDEX idx_transactions_user_type_date (user_id, transaction_type, transaction_date)
) ENGINE=InnoDB;

-- 4. Monthly Budgets table (one budget per user per month/year)
CREATE TABLE IF NOT EXISTS budgets (
    budget_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    month TINYINT NOT NULL,
    year SMALLINT NOT NULL,
    budget_amount DECIMAL(12, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_budgets_user
        FOREIGN KEY (user_id) REFERENCES users (user_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT uq_budgets_user_month_year UNIQUE (user_id, month, year),
    CONSTRAINT chk_budgets_month CHECK (month BETWEEN 1 AND 12),
    CONSTRAINT chk_budgets_year CHECK (year BETWEEN 2000 AND 2100),
    CONSTRAINT chk_budgets_amount CHECK (budget_amount >= 0)
) ENGINE=InnoDB;

-- Default categories (inserted idempotently when not already present)
INSERT INTO categories (user_id, category_name, category_type)
SELECT NULL, tmp.category_name, tmp.category_type
FROM (
    SELECT 'Food' AS category_name, 'expense' AS category_type
    UNION ALL SELECT 'Travel', 'expense'
    UNION ALL SELECT 'Shopping', 'expense'
    UNION ALL SELECT 'Bills', 'expense'
    UNION ALL SELECT 'Education', 'expense'
    UNION ALL SELECT 'Health', 'expense'
    UNION ALL SELECT 'Entertainment', 'expense'
    UNION ALL SELECT 'Other Expense', 'expense'
    UNION ALL SELECT 'Salary', 'income'
    UNION ALL SELECT 'Freelance', 'income'
    UNION ALL SELECT 'Investment', 'income'
    UNION ALL SELECT 'Gift', 'income'
    UNION ALL SELECT 'Other Income', 'income'
) AS tmp
WHERE NOT EXISTS (
    SELECT 1
    FROM categories c
    WHERE c.user_id IS NULL
      AND c.category_name = tmp.category_name
      AND c.category_type = tmp.category_type
);
