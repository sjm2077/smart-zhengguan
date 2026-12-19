-- Student portrait demo dataset v1
-- Purpose: portal visualization and interaction only. This is not official student data.

CREATE TABLE IF NOT EXISTS portrait_demo_student (
  student_key VARCHAR(32) PRIMARY KEY,
  masked_name VARCHAR(32) NOT NULL,
  grade_name VARCHAR(16) NOT NULL,
  major_name VARCHAR(64) NOT NULL,
  class_name VARCHAR(64) NOT NULL,
  education_level VARCHAR(32) NOT NULL,
  student_status VARCHAR(24) NOT NULL DEFAULT 'active',
  is_demo TINYINT NOT NULL DEFAULT 1,
  source_name VARCHAR(64) NOT NULL DEFAULT 'student_portrait_demo_v1',
  updated_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS portrait_demo_student_metric (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  student_key VARCHAR(32) NOT NULL,
  semester_name VARCHAR(24) NOT NULL,
  score_index DECIMAL(5,2),
  course_completion_rate DECIMAL(5,2),
  credit_completion_rate DECIMAL(5,2),
  attendance_rate DECIMAL(5,2),
  activity_index DECIMAL(5,2),
  training_completion_rate DECIMAL(5,2),
  is_demo TINYINT NOT NULL DEFAULT 1,
  UNIQUE KEY uq_demo_student_semester (student_key, semester_name),
  CONSTRAINT fk_demo_metric_student FOREIGN KEY (student_key) REFERENCES portrait_demo_student(student_key)
);

CREATE TABLE IF NOT EXISTS portrait_demo_risk_event (
  risk_id VARCHAR(32) PRIMARY KEY,
  student_key VARCHAR(32) NOT NULL,
  risk_type VARCHAR(32) NOT NULL,
  risk_level VARCHAR(16) NOT NULL,
  rule_id VARCHAR(32) NOT NULL,
  trigger_reason VARCHAR(255) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'pending',
  triggered_at DATETIME NOT NULL,
  is_demo TINYINT NOT NULL DEFAULT 1,
  CONSTRAINT fk_demo_risk_student FOREIGN KEY (student_key) REFERENCES portrait_demo_student(student_key)
);

INSERT INTO portrait_demo_student
  (student_key, masked_name, grade_name, major_name, class_name, education_level, student_status, updated_at)
VALUES
  ('S20230201', '吴思远', '2023级', '行政管理', '行管2302班', '本科生', 'active', '2026-11-23 08:00:00'),
  ('S20240101', '陈思齐', '2024级', '国际政治', '国政2401班', '本科生', 'active', '2026-11-23 08:00:00'),
  ('S20220101', '张知行', '2022级', '政治学理论', '政治2201班', '本科生', 'active', '2026-11-23 08:00:00'),
  ('S20240201', '林清源', '2024级', '政治学与行政学', '政行2401班', '本科生', 'active', '2026-11-23 08:00:00')
ON DUPLICATE KEY UPDATE updated_at = VALUES(updated_at);

INSERT INTO portrait_demo_student_metric
  (student_key, semester_name, score_index, course_completion_rate, credit_completion_rate, attendance_rate, activity_index, training_completion_rate)
VALUES
  ('S20230201', '2026秋', 68.00, 74.00, 68.00, 76.00, 62.00, 71.00),
  ('S20240101', '2026秋', 82.00, 86.00, 79.00, 71.00, 66.00, 78.00),
  ('S20220101', '2026秋', 86.00, 91.00, 88.00, 94.00, 82.00, 78.00),
  ('S20240201', '2026秋', 90.00, 93.00, 84.00, 97.00, 88.00, 86.00)
ON DUPLICATE KEY UPDATE
  score_index = VALUES(score_index),
  course_completion_rate = VALUES(course_completion_rate),
  credit_completion_rate = VALUES(credit_completion_rate),
  attendance_rate = VALUES(attendance_rate),
  activity_index = VALUES(activity_index),
  training_completion_rate = VALUES(training_completion_rate);

INSERT INTO portrait_demo_risk_event
  (risk_id, student_key, risk_type, risk_level, rule_id, trigger_reason, triggered_at)
VALUES
  ('STU-DEMO-001', 'S20230201', 'academic_progress', 'high', 'STU-ACADEMIC-001', 'Credit completion below 75% and score trend declined', '2026-11-23 08:30:00'),
  ('STU-DEMO-002', 'S20240101', 'attendance_activity', 'medium', 'STU-ACTIVITY-002', 'Attendance below 80% and activity declined for four weeks', '2026-11-22 14:10:00'),
  ('STU-DEMO-003', 'S20220101', 'training_milestone', 'low', 'STU-GROWTH-003', 'Training milestone progress below grade baseline', '2026-11-20 10:05:00')
ON DUPLICATE KEY UPDATE trigger_reason = VALUES(trigger_reason), triggered_at = VALUES(triggered_at);
