/** Navigation shapes the UI draws: tabs in a TabBar, and links in a LinkList. */

/** One tab in a TabBar: a link, and whether it's the page being shown. */
export type TabBarItem = {
  id: string;
  label: string;
  href: string;
  isActive: boolean;
};
