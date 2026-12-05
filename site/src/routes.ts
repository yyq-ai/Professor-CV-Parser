/** 导航与路由的唯一来源：Navbar 和 Routes 都从这张表生成，避免两处漂移。 */

export interface NavItem {
  path: string
  /** 完整标签（桌面端） */
  label: string
  /** 窄屏下的短标签 */
  shortLabel: string
  /** 页面内的大标题 */
  title: string
  /** 页面副标题，说明这一栏对应 CV 的哪个栏目 */
  lede?: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    path: '/',
    label: 'Home',
    shortLabel: 'Home',
    title: 'Home',
  },
  {
    path: '/research',
    label: 'Research',
    shortLabel: 'Research',
    title: 'Research Interests',
    lede: 'Research Interests',
  },
  {
    path: '/publications',
    label: 'Publications',
    shortLabel: 'Publications',
    title: 'Publications',
  },
  {
    path: '/teaching',
    label: 'Teaching & Students',
    shortLabel: 'Teaching',
    title: 'Teaching & Students',
    lede: 'Teaching · Students',
  },
  {
    path: '/activities',
    label: 'Professional Activities',
    shortLabel: 'Activities',
    title: 'Professional Activities',
  },
  {
    path: '/awards',
    label: 'Awards',
    shortLabel: 'Awards',
    title: 'Honors and Awards',
    lede: 'Honors and Awards',
  },
  {
    path: '/patents',
    label: 'Patents',
    shortLabel: 'Patents',
    title: 'Patents',
  },
  {
    path: '/funding',
    label: 'Funding',
    shortLabel: 'Funding',
    title: 'Funding & Project',
  },
  {
    path: '/cv',
    label: 'CV',
    shortLabel: 'CV',
    title: 'Curriculum Vitae',
  },
]
