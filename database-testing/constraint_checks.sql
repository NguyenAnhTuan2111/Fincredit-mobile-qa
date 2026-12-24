-- Controlled DB-level transaction only: latest Phase 05 CON-01 synthetic fixture.
-- Explicit negative IDs avoid consuming sequences, which PostgreSQL never rolls back.
-- No triggers/schema are modified. The final ROLLBACK is mandatory.
\pset tuples_only on
\pset format unaligned
BEGIN;
SET LOCAL lock_timeout = '3s';
SELECT json_build_object('check','DB-10-before','outstanding',l.outstanding_amount,'loan_row_hash',md5(row_to_json(l)::text),'payment_count',(SELECT count(*) FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id=l.loan_id),'payment_rows_hash',(SELECT md5(COALESCE(json_agg(p ORDER BY p.payment_id)::text,'[]')) FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id=l.loan_id),'schedule_count',(SELECT count(*) FROM payment_schedules s WHERE s.loan_id=l.loan_id),'schedule_rows_hash',(SELECT md5(COALESCE(json_agg(s ORDER BY s.schedule_id)::text,'[]')) FROM payment_schedules s WHERE s.loan_id=l.loan_id)) FROM loans l JOIN users u ON u.user_id=l.user_id WHERE u.user_id=(SELECT user_id FROM users WHERE full_name='QA Synthetic P05 CON-01' ORDER BY user_id DESC LIMIT 1);
DO $$
DECLARE target_loan bigint; target_inst int; target_due date; code text;
BEGIN
 SELECT s.loan_id,s.installment_number,s.due_date INTO STRICT target_loan,target_inst,target_due FROM payment_schedules s JOIN loans l ON l.loan_id=s.loan_id JOIN users u ON u.user_id=l.user_id WHERE u.user_id=(SELECT user_id FROM users WHERE full_name='QA Synthetic P05 CON-01' ORDER BY user_id DESC LIMIT 1) ORDER BY s.installment_number LIMIT 1;
 IF EXISTS(SELECT 1 FROM payment_schedules WHERE schedule_id=-9223372036854775807) OR EXISTS(SELECT 1 FROM payment_schedules WHERE schedule_id=-9223372036854775806) OR EXISTS(SELECT 1 FROM payments WHERE payment_id=-9223372036854775807) THEN RAISE EXCEPTION 'Reserved negative QA test ID already exists'; END IF;
 BEGIN
  INSERT INTO payment_schedules(schedule_id,loan_id,installment_number,due_date) VALUES(-9223372036854775807,target_loan,target_inst,target_due);
  RAISE EXCEPTION 'Expected unique constraint violation did not occur';
 EXCEPTION WHEN unique_violation THEN
  GET STACKED DIAGNOSTICS code=RETURNED_SQLSTATE;
  RAISE NOTICE 'DB-09 unique SQLSTATE=%',code;
 END;
 BEGIN
  INSERT INTO payments(payment_id,schedule_id,paid_amount,paid_date,payment_method) VALUES(-9223372036854775807,-9223372036854775806,1,NOW(),'MANUAL');
  RAISE EXCEPTION 'Expected foreign key constraint violation did not occur';
 EXCEPTION WHEN foreign_key_violation THEN
  GET STACKED DIAGNOSTICS code=RETURNED_SQLSTATE;
  RAISE NOTICE 'DB-09 foreign key SQLSTATE=%',code;
 END;
END $$;
UPDATE loans SET outstanding_amount=outstanding_amount+1 WHERE loan_id=(SELECT l.loan_id FROM loans l JOIN users u ON u.user_id=l.user_id WHERE u.user_id=(SELECT user_id FROM users WHERE full_name='QA Synthetic P05 CON-01' ORDER BY user_id DESC LIMIT 1) ORDER BY l.loan_id DESC LIMIT 1);
SELECT json_build_object('check','DB-10-during','outstanding',l.outstanding_amount,'loan_row_hash',md5(row_to_json(l)::text),'payment_count',(SELECT count(*) FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id=l.loan_id),'payment_rows_hash',(SELECT md5(COALESCE(json_agg(p ORDER BY p.payment_id)::text,'[]')) FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id=l.loan_id),'schedule_count',(SELECT count(*) FROM payment_schedules s WHERE s.loan_id=l.loan_id),'schedule_rows_hash',(SELECT md5(COALESCE(json_agg(s ORDER BY s.schedule_id)::text,'[]')) FROM payment_schedules s WHERE s.loan_id=l.loan_id)) FROM loans l JOIN users u ON u.user_id=l.user_id WHERE u.user_id=(SELECT user_id FROM users WHERE full_name='QA Synthetic P05 CON-01' ORDER BY user_id DESC LIMIT 1);
ROLLBACK;
SELECT json_build_object('check','DB-10-after','outstanding',l.outstanding_amount,'loan_row_hash',md5(row_to_json(l)::text),'payment_count',(SELECT count(*) FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id=l.loan_id),'payment_rows_hash',(SELECT md5(COALESCE(json_agg(p ORDER BY p.payment_id)::text,'[]')) FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id=l.loan_id),'schedule_count',(SELECT count(*) FROM payment_schedules s WHERE s.loan_id=l.loan_id),'schedule_rows_hash',(SELECT md5(COALESCE(json_agg(s ORDER BY s.schedule_id)::text,'[]')) FROM payment_schedules s WHERE s.loan_id=l.loan_id)) FROM loans l JOIN users u ON u.user_id=l.user_id WHERE u.user_id=(SELECT user_id FROM users WHERE full_name='QA Synthetic P05 CON-01' ORDER BY user_id DESC LIMIT 1);
