const products = {
  "HEADSET": {name:"Studio headset",price:1999,stock:3},
  "KEYBOARD": {name:"Mechanical keyboard",price:2999,stock:5},
  "MOUSE": {name:"Wireless mouse",price:899,stock:8}
};
const balances = {"DEMO-101":5,"DEMO-102":2};
const reply=(res,status,payload)=>{res.statusCode=status;res.setHeader("Content-Type","application/json; charset=utf-8");res.setHeader("Cache-Control","no-store");res.end(JSON.stringify(payload))};
async function read(req){try{if(req.body!==undefined)return typeof req.body==="object"?req.body:JSON.parse(req.body);let s="";for await(const c of req){s+=c;if(s.length>4000)return null}return JSON.parse(s)}catch{return null}}
module.exports=async(req,res)=>{
 const {searchParams}=new URL(req.url,"http://localhost");
 const suite=searchParams.get("suite"),action=searchParams.get("action")||"submit";
 if(!["shop","leave"].includes(suite))return reply(res,404,{error:"UNKNOWN_SUITE"});
 if(req.method!=="POST")return reply(res,405,{error:"METHOD_NOT_ALLOWED"});
 if(req.headers.authorization!=="Bearer synthetic-recruiter-demo")return reply(res,401,{error:"UNAUTHORIZED"});
 const p=await read(req);if(!p||typeof p!=="object"||Array.isArray(p))return reply(res,400,{error:"INVALID_JSON"});
 if(suite==="shop"&&action==="submit"){
  const product=Object.hasOwn(products,p.product)?products[p.product]:null,qty=Number(p.quantity);
  if(!product||!Number.isInteger(qty)||qty<1||qty>20||typeof p.coupon!=="string")return reply(res,422,{error:"INVALID_CART",message:"Select a product and enter a whole quantity from 1 to 20."});
  if(qty>product.stock)return reply(res,409,{error:"OUT_OF_STOCK",message:"Only "+product.stock+" units available."});
  if(p.coupon!==""&&p.coupon!=="DEMO10")return reply(res,422,{error:"INVALID_COUPON",message:"Coupon is invalid or expired."});
  const subtotal=product.price*qty,discount=p.coupon==="DEMO10"?Math.round(subtotal*.1):0;
  return reply(res,201,{status:"Confirmed",product:product.name,quantity:qty,subtotal,discount,total:subtotal-discount,synthetic:true});
 }
 if(suite==="leave"&&action==="submit"){
  const balance=Object.hasOwn(balances,p.employee)?balances[p.employee]:null;
  const validDate=s=>typeof s==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s))&&new Date(s).toISOString().slice(0,10)===s;
  if(balance===null||!validDate(p.start)||!validDate(p.end)||!["Annual","Personal"].includes(p.kind))return reply(res,422,{error:"INVALID_REQUEST",message:"Select a demo employee, leave type and valid dates."});
  const days=(Date.parse(p.end)-Date.parse(p.start))/86400000+1;
  if(days<1)return reply(res,422,{error:"INVALID_DATE_RANGE",message:"End date must be on or after start date."});
  if(days>balance)return reply(res,409,{error:"INSUFFICIENT_BALANCE",message:"Only "+balance+" leave days available."});
  return reply(res,201,{status:"Pending approval",employee:p.employee,days,remaining:balance-days,synthetic:true});
 }
 if(suite==="leave"&&action==="approve"){
  if(p.role!=="Manager")return reply(res,403,{error:"FORBIDDEN"});
  if(p.status!=="Pending approval")return reply(res,409,{error:"INVALID_TRANSITION"});
  return reply(res,200,{status:"Approved",synthetic:true});
 }
 return reply(res,404,{error:"NOT_FOUND"});
};
