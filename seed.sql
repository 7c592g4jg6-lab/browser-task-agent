INSERT INTO orders (
    id,
    customer_name,
    amount,
    refunded_amount,
    status
) VALUES
    ('ORD-1001', '客户甲', 128.00, 0.00, 'paid'),
    ('ORD-1002', '客户乙', 59.00, 59.00, 'refunded'),
    ('ORD-1003', '客户丙', 980.00, 0.00, 'paid'),
    ('ORD-1004', '客户丁', 200.00, 0.00, 'cancelled'),
    ('ORD-1005', '客户戊', 75.00, 0.00, 'paid')
ON DUPLICATE KEY UPDATE
    customer_name = VALUES(customer_name),
    amount = VALUES(amount),
    refunded_amount = VALUES(refunded_amount),
    status = VALUES(status);

