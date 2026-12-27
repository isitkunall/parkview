-- D-020: the car park is called "B7 Car Park", code b7-lot, in every stored row. Nothing is deleted.
PRAGMA defer_foreign_keys = ON;
UPDATE facility SET id = 'b7-lot', name = 'B7 Car Park (schematic)' WHERE id = 'demo-lot';
UPDATE layout SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE bay SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE bay_shape SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE device SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE media SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE batch SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE observation SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE bay_state SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE allocation SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE advance_request SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE audit SET facility_id = 'b7-lot' WHERE facility_id = 'demo-lot';
UPDATE meta SET value = json_set(value, '$.facility', 'b7-lot')
  WHERE key = 'scenario' AND json_extract(value, '$.facility') = 'demo-lot';
