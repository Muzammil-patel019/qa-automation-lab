const { DatabaseSync } = require('node:sqlite');
function runDatabaseChecks(){
 const db=new DatabaseSync(':memory:');
 try {
  db.exec("PRAGMA foreign_keys=ON; CREATE TABLE patients(id INTEGER PRIMARY KEY, label TEXT NOT NULL); CREATE TABLE orders(accession TEXT PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients(id), status TEXT NOT NULL CHECK(status IN ('Registered','Completed','Approved'))); INSERT INTO patients VALUES(1,'Demo Alex'),(2,'Demo Robin'); INSERT INTO orders VALUES('LAB-0042',1,'Completed'),('LAB-0043',2,'Registered');");
  const cases=[];
  const check=(id,name,sql,expected,fn)=>{const start=performance.now();let actual,detail;try{actual=fn();detail=JSON.stringify(actual)}catch(e){actual='error';detail=e.code||'SQL error'}cases.push({id,name,sql,expected,actual:detail,status:JSON.stringify(actual)===JSON.stringify(expected)?'passed':'failed',durationMs:Math.round((performance.now()-start)*1000)/1000})};
  check('DB-01','Patient/order join',"SELECT p.label, o.status FROM orders o JOIN patients p ON p.id=o.patient_id WHERE accession='LAB-0042';",{label:'Demo Alex',status:'Completed'},()=>({...db.prepare("SELECT p.label,o.status FROM orders o JOIN patients p ON p.id=o.patient_id WHERE accession=?").get('LAB-0042')}));
  check('DB-02','Unique accession constraint',"INSERT INTO orders VALUES('LAB-0042',1,'Registered');",'duplicate rejected',()=>{try{db.prepare('INSERT INTO orders VALUES(?,?,?)').run('LAB-0042',1,'Registered');return 'not rejected'}catch(e){return /UNIQUE constraint failed/i.test(e.message)?'duplicate rejected':'unexpected error'}});
  check('DB-03','Transaction rollback',"BEGIN; UPDATE orders SET status='Approved' WHERE accession='LAB-0042'; ROLLBACK; SELECT status FROM orders WHERE accession='LAB-0042';",'Completed',()=>{db.exec("BEGIN; UPDATE orders SET status='Approved' WHERE accession='LAB-0042'; ROLLBACK;");return db.prepare('SELECT status FROM orders WHERE accession=?').get('LAB-0042').status});
  check('DB-04','Foreign key integrity',"INSERT INTO orders VALUES('LAB-0044',99,'Registered');",'foreign key rejected',()=>{try{db.prepare('INSERT INTO orders VALUES(?,?,?)').run('LAB-0044',99,'Registered');return 'not rejected'}catch(e){return /FOREIGN KEY constraint failed/i.test(e.message)?'foreign key rejected':'unexpected error'}});
  return {engine:'SQLite · isolated in-memory fixture',persistence:false,executedAt:new Date().toISOString(),checks:cases};
 } finally {db.close()}
}
module.exports=async(req,res)=>{
 res.setHeader('Content-Type','application/json; charset=utf-8');res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
 if(req.method!=='GET'){res.statusCode=405;return res.end(JSON.stringify({error:'METHOD_NOT_ALLOWED'}))}
 try{res.statusCode=200;res.end(JSON.stringify(runDatabaseChecks()))}catch{res.statusCode=500;res.end(JSON.stringify({error:'FIXTURE_EXECUTION_ERROR'}))}
};
module.exports.runDatabaseChecks=runDatabaseChecks;
