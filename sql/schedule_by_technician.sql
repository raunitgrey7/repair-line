-- Tomorrow's schedule, technician by technician.
SELECT t.name AS technician, s.slot, c.name AS customer, v.appliance,
       v.problem, v.landmark, v.status, s.reason
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v ON v.id = s.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE s.visit_date = %(day)s
ORDER BY t.id, s.slot;
