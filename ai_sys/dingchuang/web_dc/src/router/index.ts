import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/store/user'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { public: true, title: '登录' },
    },
    {
      path: '/',
      component: () => import('@/layout/AppLayout.vue'),
      redirect: '/dashboard',
      children: [
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('@/views/DashboardView.vue'),
          meta: { title: '首页', icon: 'HomeFilled' },
        },
        {
          path: 'companies',
          name: 'companies',
          component: () => import('@/views/CompanyListView.vue'),
          meta: { title: '公司主体', icon: 'Briefcase', menuGroup: '基础资料' },
        },
        {
          path: 'service-providers',
          name: 'service-providers',
          component: () => import('@/views/ServiceProviderListView.vue'),
          meta: { title: '服务商', icon: 'Service', menuGroup: '基础资料' },
        },
        {
          path: 'shops',
          name: 'shops',
          component: () => import('@/views/ShopListView.vue'),
          meta: { title: '店铺管理', icon: 'Shop', menuGroup: '基础资料' },
        },
        {
          path: 'addresses',
          name: 'addresses',
          component: () => import('@/views/BasicAddressListView.vue'),
          meta: { title: '地址(基础地址)', icon: 'Location', menuGroup: '基础资料' },
        },
        {
          path: 'address-usages',
          name: 'address-usages',
          component: () => import('@/views/AddressUsageListView.vue'),
          meta: { title: '地址使用记录', icon: 'Document', menuGroup: '基础资料' },
        },
        {
          path: 'users',
          name: 'users',
          component: () => import('@/views/UserListView.vue'),
          meta: { title: '用户管理', icon: 'User', menuGroup: '设置' },
        },
        {
          path: 'roles',
          name: 'roles',
          component: () => import('@/views/RoleListView.vue'),
          meta: { title: '角色管理', icon: 'UserFilled', menuGroup: '设置' },
        },
        {
          path: 'settings/departments',
          name: 'settings-departments',
          component: () => import('@/views/settings/DepartmentListView.vue'),
          meta: { title: '部门管理', icon: 'OfficeBuilding', menuGroup: '设置' },
        },
        {
          path: 'ziniao',
          name: 'ziniao',
          component: () => import('@/views/ZiniaoView.vue'),
          meta: { title: '紫鸟浏览器数据清单', icon: 'Connection', menuGroup: '源数据' },
        },
        {
          path: 'profile',
          name: 'profile',
          component: () => import('@/views/ProfileView.vue'),
          meta: { title: '个人中心', hideInMenu: true },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
      meta: { public: true, title: '页面不存在' },
    },
  ],
})

router.beforeEach(async (to) => {
  const store = useUserStore()
  document.title = to.meta.title
    ? `${to.meta.title} - ${import.meta.env.VITE_APP_TITLE || '鼎创店铺信息系统'}`
    : import.meta.env.VITE_APP_TITLE || '鼎创店铺信息系统'

  if (to.meta.public) {
    if (to.name === 'login' && store.isLoggedIn()) {
      return { name: 'dashboard' }
    }
    return true
  }

  if (!store.isLoggedIn()) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (!store.userInfo) {
    try {
      await store.fetchMe()
    } catch {
      store.logout()
      return { name: 'login' }
    }
  }

  return true
})

export default router
