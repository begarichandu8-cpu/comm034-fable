CREATE TABLE IF NOT EXISTS story (
    digest VARCHAR PRIMARY KEY, recorded TIMESTAMPTZ,
    words INTEGER, sentences INTEGER, longest INTEGER
);
CREATE TABLE IF NOT EXISTS vocabulary (
    digest VARCHAR, kind VARCHAR, token VARCHAR, hits INTEGER
);
CREATE TABLE IF NOT EXISTS lengths (
    digest VARCHAR, words INTEGER, hits INTEGER
);
CREATE TABLE IF NOT EXISTS publication (
    published TIMESTAMPTZ, origin VARCHAR, added INTEGER, total INTEGER
);
-- report
SELECT count(*) AS stories, coalesce(sum(words),0) AS words,
       coalesce(sum(sentences),0) AS sentences,
       round(sum(words)/nullif(sum(sentences),0),2) AS mean,
       max(longest) AS longest
FROM story;
-- report
SELECT CASE WHEN words <= 5 THEN '1 to 5'
            WHEN words <= 10 THEN '6 to 10'
            WHEN words <= 15 THEN '11 to 15'
            ELSE '16 or more' END AS band,
       sum(hits) AS frequency
FROM lengths GROUP BY band ORDER BY min(words);
-- report
SELECT token, sum(hits) AS uses, count(*) AS stories
FROM vocabulary WHERE kind = 'openings'
GROUP BY token ORDER BY uses DESC, token LIMIT 8;
-- report
SELECT published, origin, added, total FROM publication
ORDER BY published DESC LIMIT 12;
