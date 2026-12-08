'use client';
import { Button } from '@/components/ui/button';
export default function ErrorPage({reset}:{reset:()=>void}){return <div className="container section"><h1>This page could not be loaded</h1><p>Please try again. Your saved projects remain available.</p><Button onClick={reset}>Try again</Button></div>;}
