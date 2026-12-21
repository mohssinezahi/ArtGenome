import type {Metadata} from 'next';
import './globals.css';
import './investigation.css';
export const metadata:Metadata={title:'ArtGenome — Investigation visuelle',description:'Rechercher des ressemblances visuelles et examiner des pistes documentaires autour des œuvres sans auteur identifié.'};
export default function Layout({children}:{children:React.ReactNode}){return <html lang="fr"><body>{children}</body></html>;}
