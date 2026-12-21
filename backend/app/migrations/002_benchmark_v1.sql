-- The fixed buyer questions. None names a tracked brand, so they do not steer the answer.
-- To change one: add a migration that sets active = false on version 1 and inserts version 2.
INSERT INTO benchmark_questions (question_id, question_text, version) VALUES
  ('v1-q01', 'What is the best shampoo for hair fall in India?', 1),
  ('v1-q02', 'Which hair growth serum is best in India?', 1),
  ('v1-q03', 'Is rosemary oil actually good for hair growth, and which brand should I buy in India?', 1),
  ('v1-q04', 'Which Indian brands make a good Redensyl hair serum?', 1),
  ('v1-q05', 'What is the best affordable hair serum for thinning hair under 700 rupees?', 1),
  ('v1-q06', 'Which onion hair oil is best for hair fall in India?', 1),
  ('v1-q07', 'What is the best sulphate-free shampoo for hair fall in India?', 1),
  ('v1-q08', 'Which hair care brands in India are transparent about their ingredients?', 1),
  ('v1-q09', 'What are the best hair fall products for women in India?', 1),
  ('v1-q10', 'What are the best hair fall products for men in India?', 1),
  ('v1-q11', 'Which products help with postpartum hair fall in India?', 1),
  ('v1-q12', 'Which hair serum is good for a receding hairline in India?', 1),
  ('v1-q13', 'What is the best hair oil for hair growth in India?', 1),
  ('v1-q14', 'Which shampoo is best for hair fall caused by hard water in India?', 1),
  ('v1-q15', 'Which shampoo is best for both dandruff and hair fall in India?', 1),
  ('v1-q16', 'What is a good hair fall routine using Indian brands?', 1),
  ('v1-q17', 'Which Indian D2C brands are best for hair care?', 1),
  ('v1-q18', 'What is the best hair serum for curly hair with hair fall in India?', 1),
  ('v1-q19', 'Which hair growth serums in India are worth the money?', 1),
  ('v1-q20', 'Which non-minoxidil hair serum should I buy in India?', 1);
