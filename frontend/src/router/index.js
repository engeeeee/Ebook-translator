import { createRouter, createWebHistory } from 'vue-router'

const routes = [
    {
        path: '/',
        name: 'Home',
        component: () => import('../views/HomeView.vue')
    },
    {
        path: '/project/:id',
        name: 'Project',
        component: () => import('../views/ProjectView.vue'),
        children: [
            {
                path: '',
                name: 'ProjectOverview',
                component: () => import('../views/ProjectOverview.vue')
            },
            {
                path: 'glossary',
                name: 'Glossary',
                component: () => import('../views/GlossaryView.vue')
            },
            {
                path: 'style',
                name: 'StyleGuide',
                component: () => import('../views/StyleGuideView.vue')
            },
            {
                path: 'translate',
                name: 'Translate',
                component: () => import('../views/TranslateView.vue')
            },
            {
                path: 'preview',
                name: 'Preview',
                component: () => import('../views/PreviewView.vue')
            },
            {
                path: 'export',
                name: 'Export',
                component: () => import('../views/ExportView.vue')
            }
        ]
    }
]

const router = createRouter({
    history: createWebHistory(),
    routes
})

export default router
