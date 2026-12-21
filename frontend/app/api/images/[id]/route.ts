import {readFile} from 'node:fs/promises';
import {imageFile} from '@/lib/catalog';
export async function GET(_:Request,{params}:{params:Promise<{id:string}>}){
 const {id}=await params;if(!/^\d+$/.test(id))return new Response('Image introuvable',{status:404});
 try{const item=await imageFile(Number(id));if(!item)return new Response('Image introuvable',{status:404});
 return new Response(await readFile(item.file),{headers:{'Content-Type':item.type,'Cache-Control':'public, max-age=3600','X-Content-Type-Options':'nosniff'}});
 }catch{return new Response('Image indisponible',{status:404});}
}
