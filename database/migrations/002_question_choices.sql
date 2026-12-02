ALTER TABLE questions
ADD COLUMN choices_json TEXT NOT NULL DEFAULT '[]';
