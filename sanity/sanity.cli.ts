import { defineCliConfig } from 'sanity/cli'

export default defineCliConfig({
  api: {
    projectId: process.env.SANITY_STUDIO_PROJECT_ID || 'n5iw5yjl',
    dataset: process.env.SANITY_STUDIO_DATASET || 'production',
  },
})
