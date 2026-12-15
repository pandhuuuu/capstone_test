import { defineConfig } from 'sanity'
import { structureTool } from 'sanity/structure'
import { visionTool } from '@sanity/vision'
import { schemaTypes } from './schemaTypes'

export default defineConfig({
  name: 'pusdalops-bnpb',
  title: 'Pusdalops BNPB — Database Kebencanaan',
  projectId: process.env.SANITY_STUDIO_PROJECT_ID || 'n5iw5yjl',
  dataset: process.env.SANITY_STUDIO_DATASET || 'production',
  plugins: [structureTool(), visionTool()],
  schema: {
    types: schemaTypes,
  },
})
