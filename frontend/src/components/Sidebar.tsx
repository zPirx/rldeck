// frontend/src/components/Sidebar.tsx
import { cn } from "@/lib/utils";
import type { TabId } from "../App";

interface NavItem {
  id: TabId;
  icon: string;
  label: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "workshop", icon: "⚙", label: "Workshop" },
  { id: "arena",    icon: "⚔", label: "Arena" },
  { id: "settings", icon: "◈", label: "Settings" },
];

interface SidebarProps {
  activeTab: TabId;
  onTabChange: (tab: TabId) => void;
  wsConnected: boolean;
}

export function Sidebar({ activeTab, onTabChange, wsConnected }: SidebarProps) {
  return (
    <nav className="sidebar">
      <div className="sidebar-brand">
        <span className="brand-rl">rl</span>
        <span className="brand-deck">deck</span>
      </div>

      <div className="sidebar-nav">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.id}
            className={cn("nav-item", activeTab === item.id && "nav-item--active")}
            onClick={() => onTabChange(item.id)}
            title={item.label}
          >
            <span className="nav-icon">{item.icon}</span>
            <span className="nav-label">{item.label}</span>
          </button>
        ))}
      </div>

      <div className="sidebar-footer">
        <div className={cn("ws-dot", wsConnected ? "ws-dot--on" : "ws-dot--off")} />
      </div>
    </nav>
  );
}
