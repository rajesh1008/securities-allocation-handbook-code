WITH s AS (SELECT *, row_number() OVER (PARTITION BY lot_id ORDER BY effective_at DESC,known_at DESC) AS n
 FROM status WHERE known_at<=:cut AND effective_at<=:asof),
 t AS (SELECT *, row_number() OVER (PARTITION BY lot_id ORDER BY effective_at DESC,known_at DESC) AS n
 FROM terms WHERE known_at<=:cut AND effective_at<=:asof)
SELECT l.*, s.free_units,s.pledge_id,s.effective_at AS state_at,s.known_at AS state_seen,
 t.eligible_basis,t.haircut_bp,t.proceeds_at,t.known_at AS offer_seen
 FROM lots l LEFT JOIN s ON l.lot_id=s.lot_id AND s.n=1
 LEFT JOIN t ON l.lot_id=t.lot_id AND t.n=1
 WHERE l.known_at<=:cut ORDER BY l.lot_id;
