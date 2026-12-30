\i config/schema.sql

\copy regions (region_id, region_name, country) FROM 'data/regions.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('regions', 'region_id'), MAX(region_id)) FROM regions;

\copy departments (department_id, department_name, budget) FROM 'data/departments.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('departments', 'department_id'), MAX(department_id)) FROM departments;

\copy product_categories (category_id, category_name, parent_category_id) FROM 'data/product_categories.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('product_categories', 'category_id'), MAX(category_id)) FROM product_categories;

\copy customers (customer_id, first_name, last_name, email, phone, city, state, country, region_id, registration_date, customer_segment, is_active) FROM 'data/customers.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('customers', 'customer_id'), MAX(customer_id)) FROM customers;

\copy products (product_id, product_name, category_id, department_id, unit_price, cost_price, is_active) FROM 'data/products.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('products', 'product_id'), MAX(product_id)) FROM products;

\copy orders (order_id, customer_id, order_date, status, total_amount, region_id) FROM 'data/orders.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('orders', 'order_id'), MAX(order_id)) FROM orders;

\copy order_items (order_item_id, order_id, product_id, quantity, unit_price, discount_percent, line_total) FROM 'data/order_items.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('order_items', 'order_item_id'), MAX(order_item_id)) FROM order_items;

\copy payments (payment_id, order_id, payment_date, payment_method, amount, status) FROM 'data/payments.csv' WITH (FORMAT csv, HEADER true)
SELECT setval(pg_get_serial_sequence('payments', 'payment_id'), MAX(payment_id)) FROM payments;
