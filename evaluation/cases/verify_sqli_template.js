function find(db, id) {
  db.query(`SELECT * FROM t WHERE id = ${id}`);
}
