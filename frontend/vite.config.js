import {defineConfig} from 'vite'
import tailwind from '@tailwindcss/vite'
const target = process.env.BACKEND || 'http://127.0.0.1:8000'
export default defineConfig({plugins:[tailwind()],server:{proxy:{'/api':target,'/media':target,'/admin':target,'/static':target}}})
