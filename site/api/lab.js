const TESTS=[{code:"CBC",name:"Complete blood count",department:"Haematology"},{code:"GLU",name:"Glucose",department:"Biochemistry"},{code:"LFT",name:"Liver function panel",department:"Biochemistry"}];
const TOKEN="synthetic-recruiter-demo";
function reply(res,status,payload){res.statusCode=status;res.setHeader("Content-Type","application/json; charset=utf-8");res.setHeader("Cache-Control","no-store");res.setHeader("X-Content-Type-Options","nosniff");res.end(JSON.stringify(payload))}
async function body(req){if (req.body!==undefined){try{return typeof req.body==="object"?req.body:JSON.parse(req.body)}catch{return null}}let b="";for await(const chunk of req){b+=chunk;if(b.length>4000)return null}try{return JSON.parse(b)}catch{return null}}
module.exports=async(req,res)=>{
 const action=new URL(req.url,"http://localhost").searchParams.get("action")||"health";
 const method=req.method;
 if(method==="GET"&&action==="health")return reply(res,200,{status:"ok",environment:"synthetic-sandbox",persistence:false});
 if(method==="GET"&&action==="catalog")return reply(res,200,{tests:TESTS});
 if(action==="order"||action==="approve"){
  if(method!=="POST")return reply(res,405,{error:"METHOD_NOT_ALLOWED"});
  if(req.headers.authorization!=="Bearer "+TOKEN)return reply(res,401,{error:"UNAUTHORIZED"});
  const p=await body(req);
  if(!p||typeof p!=="object")return reply(res,400,{error:"INVALID_JSON"});
  if(action==="approve"){
   if(p.role!=="Reviewer")return reply(res,403,{error:"FORBIDDEN",message:"Only reviewers may approve a completed fixture."});
   if(p.status!=="Completed")return reply(res,409,{error:"INVALID_TRANSITION"});
   return reply(res,200,{status:"Approved",synthetic:true});
  }
  const errors={};
  if(typeof p.patient!=="string"||!/^Demo [A-Za-z][A-Za-z -]{1,30}$/.test(p.patient))errors.patient="Use a synthetic name beginning with Demo.";
  if(typeof p.accession!=="string"||!/^LAB-[0-9]{4}$/.test(p.accession))errors.accession="Use LAB- followed by four digits.";
  if(!TESTS.some(x=>x.code===p.test))errors.test="Choose a valid test.";
  if(Object.keys(errors).length)return reply(res,422,{error:"VALIDATION_FAILED",errors});
  if(p.accession==="LAB-0001")return reply(res,409,{error:"DUPLICATE_ACCESSION"});
  return reply(res,201,{order:{patient:p.patient,accession:p.accession,test:p.test,status:"Registered",synthetic:true}});
 }
 return reply(res,404,{error:"NOT_FOUND"});
};
