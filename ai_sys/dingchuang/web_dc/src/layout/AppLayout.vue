<template>
  <el-container class="app-layout">
    <!-- 一级：左侧图标栏 -->
    <aside class="nav-rail">
      <div class="rail-logo">
        <img class="rail-logo__icon" src="@/assets/logo-icon.png" alt="logo" />
      </div>
      <div class="rail-items">
        <div
          v-for="item in menus"
          :key="item.title"
          class="rail-item"
          :class="{ 'is-active': item.title === activeTitle }"
          @click="onRailClick(item)"
        >
          <el-icon :size="18"><component :is="item.icon" /></el-icon>
          <span class="rail-item__label">{{ item.title }}</span>
        </div>
      </div>
    </aside>

    <!-- 二级：可伸缩菜单面板 -->
    <div v-if="activePanel" class="sub-panel-wrap">
      <aside class="sub-panel" :class="{ 'is-collapsed': subCollapsed }">
        <div class="sub-panel__inner">
          <div class="sub-panel__header"><span>{{ activePanel.title }}</span></div>
          <el-menu
            :default-active="activeMenu"
            router
            class="sub-menu"
            collapse-transition
          >
            <template v-if="activePanel.groups?.length">
              <template v-for="grp in activePanel.groups" :key="grp.group">
                <div class="sub-menu__group">{{ grp.group }}</div>
                <el-menu-item
                  v-for="child in grp.items"
                  :key="child.path"
                  :index="child.path"
                >
                  <el-icon><component :is="child.icon" /></el-icon>
                  <span>{{ child.title }}</span>
                </el-menu-item>
              </template>
            </template>
            <template v-else>
              <el-menu-item
                v-for="child in activePanel.children"
                :key="child.path"
                :index="child.path"
              >
                <el-icon><component :is="child.icon" /></el-icon>
                <span>{{ child.title }}</span>
              </el-menu-item>
            </template>
          </el-menu>
        </div>
      </aside>
      <button
        class="sub-toggle"
        :title="subCollapsed ? '展开菜单' : '收起菜单'"
        @click="togglePanel"
      >
        <el-icon :size="12">
          <ArrowLeft v-if="!subCollapsed" />
          <ArrowRight v-else />
        </el-icon>
      </button>
    </div>

    <el-container>
      <el-header class="app-header">
        <div class="app-header__left">
          <span class="app-header__title">{{ currentTitle }}</span>
        </div>
        <div class="app-header__right">
          <DiagnosticButton mode="header" />
          <el-dropdown trigger="click" @command="handleCommand">
            <span class="app-user">
              <el-icon><UserFilled /></el-icon>
              <span class="app-user__name">{{ userName }}</span>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">个人中心</el-dropdown-item>
                <el-dropdown-item command="password">修改密码</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="app-main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>

    <PasswordDialog ref="pwdDialogRef" />
  </el-container>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { useUserStore } from '@/store/user'
import { hasAnyPermission } from "@/utils/permission"
import PasswordDialog from '@/components/PasswordDialog.vue'
import DiagnosticButton from '@/components/DiagnosticButton.vue'
import appRouter from '@/router'
import { buildMenus, leafMenus, type MenuItem } from '@/router/menus'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const pwdDialogRef = ref<InstanceType<typeof PasswordDialog>>()

const title = import.meta.env.VITE_APP_TITLE || '鼎创店铺信息系统'

// 菜单由路由表生成：新增页面只需在 router 的 meta 上标 menuGroup，这里无需改动
const menus: MenuItem[] = buildMenus(appRouter.options.routes)

// 紫鸟信息目录：无任何 ziniao 权限的用户不显示（接口侧仍有 403 兜底）
if (!hasAnyPermission("ziniao:")) {
  const idx = menus.findIndex((m) => m.title === "紫鸟信息")
  if (idx >= 0) menus.splice(idx, 1)
}

const COLLPASE_KEY = 'erp_sub_panel_collapsed'

const activeTitle = ref('')
const subCollapsed = ref(localStorage.getItem(COLLPASE_KEY) === '1')
// 最近一次展开面板的时间戳：刚展开的短时间内的外部点击不触发收起，避免误触
let lastExpandAt = 0

const activeMenu = computed(() => (route.meta.activeMenu as string) || route.path)

// 当前页面是否属于「自带整屏内嵌导航」的分组（如工具数据导入）：
// 这类页面本身就是一整屏布局，点其他一级分组时必须真正跳走，
// 否则只是左侧面板换了内容、中间还是原页面，看起来像没切换。
const inEmbeddedGroup = computed(() =>
  menus.some((m) => m.hidePanel && leafMenus(m).some((c) => c.path === route.path)),
)

// 当前路由所属的一级分组（含子菜单才有面板）
const activePanel = computed(() => {
  const item = menus.find((m) => m.title === activeTitle.value)
  if (item && item.hidePanel) return null
  if (item && leafMenus(item).length) return item
  return null
})

// 根据路由同步左侧选中分组
watch(
  activeMenu,
  (path) => {
    const owner = menus.find(
      (m) => leafMenus(m).some((c) => c.path === path) || m.path === path,
    )
    if (owner) activeTitle.value = owner.title
  },
  { immediate: true },
)

watch(subCollapsed, (v) => {
  localStorage.setItem(COLLPASE_KEY, v ? '1' : '0')
})

// 路由变化（真正切页）后面板自动收起
watch(
  () => route.path,
  () => {
    subCollapsed.value = true
  },
)

// 点击图标栏/面板以外的空白区域，面板自动收起
function onDocClick(e: MouseEvent) {
  const target = e.target as HTMLElement | null
  if (!target) return
  if (target.closest('.nav-rail') || target.closest('.sub-panel-wrap')) return
  // 刚展开的 250ms 内不响应，避免刚点开就被同一次操作误关
  if (Date.now() - lastExpandAt < 250) return
  subCollapsed.value = true
}

onMounted(() => document.addEventListener('click', onDocClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocClick))

function onRailClick(item: MenuItem) {
  const leaves = leafMenus(item)
  const currentInside = leaves.some((c) => c.path === route.path)
  activeTitle.value = item.title

  // 从内嵌导航页面（工具数据导入）切到其他分组：直接进该分组首页。
  // 否则只有面板换掉、内容区还停在原页面，用户会以为没切换。
  if (inEmbeddedGroup.value && !currentInside && leaves.length) {
    router.push(leaves[0].path)
    return
  }

  if (leaves.length && !item.hidePanel) {
    // 有二级面板的分组：只展开面板，不抢占跳转，避免“想点子菜单却先被跳走”
    if (subCollapsed.value) {
      subCollapsed.value = false
      lastExpandAt = Date.now()
    }
  } else if (leaves.length) {
    // 页面自带内嵌侧边栏（hidePanel）：没有面板可展开，直接进入页面
    if (!currentInside) {
      router.push(leaves[0].path)
    }
  } else if (item.path) {
    router.push(item.path)
  }
}

function togglePanel() {
  if (subCollapsed.value) lastExpandAt = Date.now()
  subCollapsed.value = !subCollapsed.value
}

const currentTitle = computed(() => (route.meta.title as string) || '')
const userName = computed(
  () => userStore.userInfo?.full_name || userStore.userInfo?.username || '未登录',
)

async function handleCommand(command: string) {
  if (command === 'profile') {
    router.push({ name: 'profile' })
    return
  }
  if (command === 'password') {
    pwdDialogRef.value?.open()
    return
  }
  if (command === 'logout') {
    try {
      await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
        type: 'warning',
        confirmButtonText: '退出',
        cancelButtonText: '取消',
      })
    } catch {
      return
    }
    userStore.logout()
    router.push({ name: 'login' })
  }
}
</script>

<style scoped>
.app-layout {
  height: 100%;
}

/* ---------- 一级图标栏 ---------- */
.nav-rail {
  width: 64px;
  flex-shrink: 0;
  background-color: #001529;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.rail-logo {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}

.rail-logo__icon {
  width: 28px;
  height: 28px;
  border-radius: 6px;
}

.rail-items {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 8px 0;
}

.rail-items::-webkit-scrollbar {
  width: 0;
}

.rail-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 10px 4px;
  margin: 2px 6px;
  border-radius: 8px;
  color: rgba(255, 255, 255, 0.65);
  cursor: pointer;
  user-select: none;
  transition:
    background-color 0.15s,
    color 0.15s;
}

.rail-item:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.08);
}

.rail-item.is-active {
  color: #fff;
  background: var(--el-color-primary);
}

.rail-item__label {
  font-size: 12px;
  line-height: 1.2;
  text-align: center;
  max-width: 100%;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  word-break: break-all;
}

/* ---------- 二级菜单面板 ---------- */
.sub-panel-wrap {
  position: relative;
  flex-shrink: 0;
  display: flex;
}

.sub-panel {
  width: 180px;
  overflow: hidden;
  background: #fff;
  border-right: 1px solid var(--el-border-color-light);
  transition: width 0.2s ease;
}

.sub-panel.is-collapsed {
  width: 0;
  border-right: none;
}

.sub-panel__inner {
  width: 180px;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.sub-panel__header {
  min-height: 56px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  border-bottom: 1px solid var(--el-border-color-light);
}

.sub-panel__header span {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  word-break: break-all;
  line-height: 1.4;
}

.sub-menu {
  flex: 1;
  overflow-y: auto;
  border-right: none;
  padding: 8px;
}

.sub-menu :deep(.el-menu-item) {
  height: auto;
  min-height: 40px;
  line-height: 1.4;
  display: flex;
  align-items: center;
  border-radius: 6px;
  margin: 2px 0;
  padding: 8px 12px !important;
  white-space: normal;
}

.sub-menu :deep(.el-menu-item .el-icon) {
  flex-shrink: 0;
}

/* 菜单文字过长时换行，最多两行，超出省略 */
.sub-menu :deep(.el-menu-item span:not(.el-icon)) {
  flex: 1;
  min-width: 0;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  word-break: break-all;
  line-height: 1.4;
}

.sub-menu__group {
  padding: 12px 12px 4px;
  font-size: 12px;
  line-height: 18px;
  color: var(--el-text-color-secondary);
  letter-spacing: 0.4px;
}

.sub-menu__group:first-child {
  padding-top: 4px;
}

.sub-menu :deep(.el-menu-item:hover) {
  background: var(--el-fill-color-light);
}

.sub-menu :deep(.el-menu-item.is-active) {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 500;
}

/* 面板边缘伸缩按钮 */
.sub-toggle {
  position: absolute;
  top: 50%;
  right: -11px;
  transform: translateY(-50%);
  z-index: 10;
  width: 18px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--el-border-color);
  border-radius: 0 8px 8px 0;
  background: #fff;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  padding: 0;
  box-shadow: 1px 0 4px rgba(0, 21, 41, 0.06);
}

.sub-toggle:hover {
  color: var(--el-color-primary);
}

/* ---------- 顶栏与主区 ---------- */
.app-header {
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
}

.app-header__title {
  font-size: 15px;
  font-weight: 500;
}

.app-header__right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.app-user {
  display: flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  color: #606266;
  outline: none;
}

.app-user__name {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.app-main {
  padding: 16px;
  overflow-y: auto;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
