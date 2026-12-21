const base=process.env.ARTGENOME_SIMILARITY_URL||'http://127.0.0.1:8011';
export const dynamic='force-dynamic';
async function proxy(request:Request,{params}:{params:Promise<{operation:string}>}){
 const {operation}=await params;
 if(!['status','cases','search','upload'].includes(operation))return Response.json({detail:'Route inconnue'},{status:404});
 const post=['search','upload'].includes(operation);
 if(request.method!==(post?'POST':'GET'))return Response.json({detail:'Méthode non autorisée'},{status:405});
 const origin=request.headers.get('origin');
 if(post&&origin&&!['http://127.0.0.1:3010','http://localhost:3010'].includes(origin))return Response.json({detail:'Origine refusée'},{status:403});
 try{
 let body:Uint8Array|undefined;
 if(post){const chunks:Uint8Array[]=[];let total=0;const reader=request.body?.getReader();
 if(reader){for(;;){const {done,value}=await reader.read();if(done)break;total+=value.length;if(total>8*1024*1024){await reader.cancel();return Response.json({detail:'Image trop volumineuse : maximum 8 Mo.'},{status:413});}chunks.push(value);}}
 body=new Uint8Array(total);let offset=0;for(const chunk of chunks){body.set(chunk,offset);offset+=chunk.length;}}
 const response=await fetch(`${base}/${operation}${new URL(request.url).search}`,{method:request.method,body:body as BodyInit|undefined,headers:post?{'Content-Type':request.headers.get('content-type')||'application/octet-stream'}:undefined,cache:'no-store',signal:AbortSignal.timeout(120000)});
 return new Response(await response.text(),{status:response.status,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
 }catch{return Response.json({detail:'Le moteur visuel local est indisponible. Lancez le service Python sur le port 8011.'},{status:503});}
}
export {proxy as GET,proxy as POST};
