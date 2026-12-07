'use client'
import { ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarFooter,
  SidebarRail,
  
} from "@/components/ui/sidebar"
import { NavUser } from "./nav-user"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { TeamSwitcher } from "./team-switcher"
import { color } from 'framer-motion'
import { bg } from 'date-fns/locale'
import { LayoutDashboard } from 'lucide-react'

export const AppSidebar = ({onItemSelect, selectedItem, ...props}) => {

  const perm = JSON.parse(localStorage.getItem('perm') || '{}');
  const owner = localStorage.getItem('user_type')==='owner';
  console.log(perm)

  const handleItemClick = (component) => {
    onItemSelect && onItemSelect(component)
  }

  return (
    <div className="flex font-poppins">
      <Sidebar {...props}>
        <SidebarHeader className="border-b border-border/40 p-4">
          <TeamSwitcher />
        </SidebarHeader>
        <SidebarContent>
          <SidebarGroup>
            <SidebarMenu>
            <Button 
              onClick={() => handleItemClick("Dashboard")}
              className={`w-full text-md justify-between font-semibold ${
                selectedItem === "Dashboard" 
                  ? "bg-blue-500 text-white font-medium hover:bg-blue-600" 
                  : "bg-customblue hover:bg-blue-500 text-white"
              }`}
            >
              <div className="flex items-center gap-2">
                <LayoutDashboard className="h-4 w-4" />
                Dashboard
              </div>
            </Button>
              <Collapsible className="group">
                <CollapsibleTrigger asChild>
                  <SidebarMenuButton className="w-full text-md justify-between font-semibold">
                    Inventory
                    <ChevronRight className="h-4 w-4 transition-transform duration-200 group-data-[state=open]:rotate-90" />
                  </SidebarMenuButton>
                </CollapsibleTrigger>
                <CollapsibleContent className="relative ml-4 border-l-2 border-gray-200">
                  { (owner || perm?.raw_material?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Current Products")}
                    className={`pl-3 ${
                      selectedItem === "Current Products" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Current Products
                  </SidebarMenuButton>}
                  { (owner || perm?.qr_code?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Stages")}
                    className={`pl-3 ${
                      selectedItem === "Stages" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Stages
                  </SidebarMenuButton>}
                </CollapsibleContent>
              </Collapsible>

              <Collapsible className="group">
                <CollapsibleTrigger asChild>
                  <SidebarMenuButton className="w-full text-md justify-between font-semibold">
                    Scheduling
                    <ChevronRight className="h-4 w-4 transition-transform duration-200 group-data-[state=open]:rotate-90" />
                  </SidebarMenuButton>
                </CollapsibleTrigger>
                <CollapsibleContent className="relative ml-4 border-l-2 border-gray-200">
                { (!owner && perm?.availability?.can_read) && 
                <SidebarMenuButton
                  onClick={() => handleItemClick("Availability")}
                  className={`pl-3 ${
                    selectedItem === "Availability" 
                      ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                      : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                  }`}
                >
                  Availability
                </SidebarMenuButton>
                 }
                  { (owner || perm?.branch_schedule?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Shifts")}
                    className={`pl-3 ${
                      selectedItem === "Shifts" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Shifts
                  </SidebarMenuButton>}
                  { (owner || perm?.branch_schedule?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Branch Schedule")}
                    className={`pl-3 ${
                      selectedItem === "Branch Schedule" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Branch Schedule
                  </SidebarMenuButton>}
                   { (!owner && perm?.employee_schedule?.can_read) && 
                  <SidebarMenuButton
                    onClick={() => handleItemClick("My Schedule")}
                    className={`pl-3 ${
                      selectedItem === "My Schedule" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    My schedule
                  </SidebarMenuButton>
                   }
                </CollapsibleContent>
              </Collapsible>

              {(owner || perm?.machine?.can_read || perm?.machine_condition?.can_read) && (
                <Collapsible className="group">
                  <CollapsibleTrigger asChild>
                    <SidebarMenuButton className="w-full text-md justify-between font-semibold">
                      Machines
                      <ChevronRight className="h-4 w-4 transition-transform duration-200 group-data-[state=open]:rotate-90" />
                    </SidebarMenuButton>
                  </CollapsibleTrigger>
                  <CollapsibleContent className="relative ml-4 border-l-2 border-gray-200">
                    {perm?.machine?.can_read && (
                      <SidebarMenuButton
                        onClick={() => handleItemClick("All Machines")}
                        className={`pl-3 ${
                          selectedItem === "All Machines"
                            ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black"
                            : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                        }`}
                      >
                        All Machines
                      </SidebarMenuButton>
                    )}
                    {perm?.machine_condition?.can_read && (
                      <SidebarMenuButton
                        onClick={() => handleItemClick("Machine Condition")}
                        className={`pl-3 ${
                          selectedItem === "Machine Condition"
                            ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black"
                            : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                        }`}
                      >
                        Machine Condition
                      </SidebarMenuButton>
                    )}
                  </CollapsibleContent>
                </Collapsible>
              )}

              { (owner || perm?.prediction?.can_create) && <Collapsible className="group">
                <CollapsibleTrigger asChild>
                  <SidebarMenuButton className="w-full text-md justify-between font-semibold">
                    Prediction
                    <ChevronRight className="h-4 w-4 transition-transform duration-200 group-data-[state=open]:rotate-90" />
                  </SidebarMenuButton>
                </CollapsibleTrigger>
                <CollapsibleContent className="relative ml-4 border-l-2 border-gray-200">
                  { (owner || perm?.branch_schedule?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Order Prediction")}
                    className={`pl-3 ${
                      selectedItem === "Order Prediction" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Order Prediction
                  </SidebarMenuButton>}
                  { (owner || perm?.branch_schedule?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Sales Prediction")}
                    className={`pl-3 ${
                      selectedItem === "Sales Prediction" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Sales Prediction
                  </SidebarMenuButton>}
                </CollapsibleContent>
              </Collapsible>}

              {(!owner && perm?.menu_item?.can_read || perm?.menu_item?.can_create) && <Collapsible className="group">
                <CollapsibleTrigger asChild>
                  <SidebarMenuButton className="w-full text-md justify-between font-semibold">
                    Order
                    <ChevronRight className="h-4 w-4 transition-transform duration-200 group-data-[state=open]:rotate-90" />
                  </SidebarMenuButton>
                </CollapsibleTrigger>
                <CollapsibleContent className="relative ml-4 border-l-2 border-gray-200">
                  { (perm?.menu_item?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Menu")}
                    className={`pl-3 ${
                      selectedItem === "Menu" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Menu 
                  </SidebarMenuButton>}
                  { (perm?.menu_item?.can_create) && <SidebarMenuButton
                    onClick={() => handleItemClick("Create Product")}
                    className={`pl-3 ${
                      selectedItem === "Create Product" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Create  Product
                  </SidebarMenuButton>}
                  { (perm?.order_history?.can_read) && <SidebarMenuButton
                    onClick={() => handleItemClick("Bill Display")}
                    className={`pl-3 ${
                      selectedItem === "Bill Display" 
                        ? "bg-gray-200 text-black dark:text-white font-medium dark:bg-sidebar-primary ml-3 max-w-[180px] hover:bg-gray-200 hover:text-black" 
                        : "ml-3 hover:bg-sidebar-accent max-w-[180px] hover:text-sidebar-accent-foreground"
                    }`}
                  >
                    Bill   Display
                  </SidebarMenuButton>}
                </CollapsibleContent>
              </Collapsible>}

            </SidebarMenu>
          </SidebarGroup>
        </SidebarContent>
        <SidebarFooter>
          <NavUser />
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>
    </div>
  )
}