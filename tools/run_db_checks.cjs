const {runDatabaseChecks}=require('../site/api/engineering.js');
const report=runDatabaseChecks();
console.log(JSON.stringify(report,null,2));
if(report.checks.some(x=>x.status!=='passed'))process.exitCode=1;
