
import { useState } from "react"
import { ChevronRight } from 'lucide-react'
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  SidebarGroup,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
} from "@/components/ui/sidebar"

export const NavMain = ({ items, onItemSelect, selectedItem }) => {
  const [openItems, setOpenItems] = useState({})

  const toggleItem = (itemId) => {
    setOpenItems(prev => ({ ...prev, [itemId]: !prev[itemId] }))
  }

  const handleItemClick = (item) => {
    if (item.items) {
      toggleItem(item.id)
    } else {
      onItemSelect(item.id)
    }
  }

  const handleSubItemClick = (mainItem, subItem) => {
    onItemSelect(subItem.id)
    setOpenItems(prev => ({ ...prev, [mainItem.id]: true }))
  }

  const isItemSelected = (item) => {
    return selectedItem === item.id || (item.items && item.items.some(subItem => subItem.id === selectedItem))
  }

  return (
    <SidebarGroup>
      <SidebarGroupLabel>Platform</SidebarGroupLabel>
      <SidebarMenu>
        {items.map((item) => (
          <Collapsible
            key={item.id}
            open={openItems[item.id] || isItemSelected(item)}
            onOpenChange={() => toggleItem(item.id)}
            asChild
            className="group/collapsible"
          >
            <SidebarMenuItem>
              <CollapsibleTrigger asChild>
                <SidebarMenuButton 
                  tooltip={item.title}
                  onClick={() => handleItemClick(item)}
                  className={isItemSelected(item) ? 'bg-accent text-accent-foreground' : ''}
                >
                  {item.icon && <item.icon />}
                  <span>{item.title}</span>
                  {item.items && (
                    <ChevronRight 
                      className={`ml-auto transition-transform duration-200 ${
                        openItems[item.id] || isItemSelected(item) ? 'rotate-90' : ''
                      } group-data-[state=open]/collapsible:rotate-90`} 
                    />
                  )}
                </SidebarMenuButton>
              </CollapsibleTrigger>
              {item.items && (
                <CollapsibleContent>
                  <SidebarMenuSub>
                    {item.items.map((subItem) => (
                      <SidebarMenuSubItem key={subItem.id}>
                        <SidebarMenuSubButton
                          onClick={() => handleSubItemClick(item, subItem)}
                          className={selectedItem === subItem.id ? 'bg-accent text-accent-foreground' : ''}
                        >
                          <span>{subItem.title}</span>
                        </SidebarMenuSubButton>
                      </SidebarMenuSubItem>
                    ))}
                  </SidebarMenuSub>
                </CollapsibleContent>
              )}
            </SidebarMenuItem>
          </Collapsible>
        ))}
      </SidebarMenu>
    </SidebarGroup>
  )
}
