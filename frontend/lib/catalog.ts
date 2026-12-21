import { readFile, realpath } from 'node:fs/promises';
import path from 'node:path';
export type Artwork = {object_id:number;title:string;artist:string;category:string;culture:string;object_date:string;medium:string;department:string;dimensions:string;credit_line:string;source_url:string;image_width:number;image_height:number;date_begin:number;date_end:number;image_license:string};
export const root=path.resolve(process.env.ARTGENOME_ROOT || path.join(process.cwd(),'..'));
type RecordRow=Artwork & {image_path:string;is_public_domain:boolean};
export async function records():Promise<RecordRow[]> {
 const text=await readFile(path.join(root,'data/processed/manifest.jsonl'),'utf8');
 return text.split(/\r?\n/).filter(Boolean).map(line=>JSON.parse(line) as RecordRow).filter(row=>row.is_public_domain===true);
}
export async function catalog(){
 const rows=await records();
 return rows.map(r=>Object.fromEntries(['object_id','title','artist','category','culture','object_date','medium','department','dimensions','credit_line','source_url','image_width','image_height','date_begin','date_end','image_license'].map(k=>[k,r[k as keyof RecordRow]??'']))) as Artwork[];
}
export async function imageFile(id:number){
 const row=(await records()).find(r=>r.object_id===id);
 if(!row)return null;
 const base=await realpath(path.join(root,'data/images'));
 const file=await realpath(path.resolve(root,row.image_path));
 const rel=path.relative(base,file);
 if(rel.startsWith('..')||path.isAbsolute(rel))return null;
 return {file,type:path.extname(file).toLowerCase()==='.png'?'image/png':'image/jpeg'};
}
