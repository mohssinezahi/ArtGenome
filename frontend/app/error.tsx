'use client';
export default function ErrorPage({reset}:{reset:()=>void}){return <main className="failure"><h1>Une erreur est survenue.</h1><p>Le catalogue reste intact. Réessayez de charger la page.</p><button onClick={reset}>Réessayer</button></main>;}
