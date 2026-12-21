import {catalog} from '@/lib/catalog';
export const dynamic='force-dynamic';
export async function GET(){try{return Response.json({artworks:await catalog(),source:'The Metropolitan Museum of Art',scope:'Échantillon de la phase 1 ; métadonnées du catalogue, sans modèle IA.'});}catch{return Response.json({error:'Catalogue indisponible. Vérifiez le manifeste et ARTGENOME_ROOT.'},{status:503});}}
