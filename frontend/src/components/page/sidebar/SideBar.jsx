import React, { useEffect, useState } from 'react';
import { AppSidebar } from "@/components/page/sidebar/app-sidebar"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { InventoryDash } from '@/pages/inventory/InventoryDash';
import { Availability } from '@/pages/sheduling/Availability';
import { Stages } from '@/pages/inventory/Stages';
import { Shifts } from '@/pages/sheduling/Shifts';
import { ModeToggle } from '@/components/ui/mode-toggle';
import { useNavigate } from 'react-router-dom';
import { CurrentProducts } from '@/pages/inventory/CurrentProducts';
import { Schedules } from '@/pages/sheduling/Schedules';
import { MySchedule } from '@/pages/sheduling/MySchedule';
import { RequestList } from '@/pages/sheduling/ScheduleRequests';
import { AllMachines } from '@/pages/Machines/AllMachines';
import { MachineCondition } from '@/pages/Machines/MachineCondition';
import { SalesPredictionDashboard } from '@/pages/prediction/SalesPrediction';
import { OrderPredictionDashboard } from '@/pages/prediction/OrderPrediction';

import {CreateProduct} from '@/pages/order/CreateProduct';
import CheckoutInteraction from '@/pages/order/ProductCheckout';
import BillDisplay from '@/components/page/order/BillDisplay';


const getComponentByTitle = (title) => {
  const components = {
    "Dashboard":() => <InventoryDash />,
    "Availability": () => <Availability />,
    "Stages": () => <Stages />,
    "Current Products": () => <CurrentProducts />,
    "Shifts": () => <Shifts />,
    "Branch Schedule": () => <Schedules />,
    "My Schedule": () => <MySchedule />,
    "ScheduleRequest": () => <RequestList />,
    "All Machines": () => <AllMachines />,
    "Machine Condition": () => <MachineCondition />,
    "Sales Prediction": () => <SalesPredictionDashboard />,
    "Order Prediction": () => <OrderPredictionDashboard />,
    "Menu":() => <CheckoutInteraction/>,
    "Create Product":() => <CreateProduct/>,
    "Bill Display":()=><BillDisplay/>,

  };

  return components[title] || (() => <div>Component not found</div>);
};

export const Sidebar = () => {
  const [selectedItem, setSelectedItem] = useState('Current Products');
  const ContentComponent = getComponentByTitle(selectedItem);

  const handleItemSelect = (itemId) => {
    setSelectedItem(itemId);
  };
  const nav = useNavigate();

  useEffect(() => {
    const jwt = JSON.parse(localStorage.getItem('jwt')) || null;
    if (!jwt){
      nav('\login');
    } 
  },[])

  return (
    <SidebarProvider>
      <div className="flex h-screen w-screen">
        <AppSidebar onItemSelect={handleItemSelect} selectedItem={selectedItem} />
        <SidebarInset>
          <header className="flex bg-primary w-full justify-between pr-4 h-16 shrink-0 items-center gap-2 border-b transition-[width,height] ease-linear group-has-[[data-collapsible=icon]]/sidebar-wrapper:h-12">
            <div className="flex items-center gap-2 px-4">
              <SidebarTrigger className="-ml-1 text-white" />
              <Separator orientation="vertical" className="dark:bg-white mr-2 h-4" />
              <p className="font-poppins font-semibold text-white">
                {selectedItem}
              </p>
            </div>
              <ModeToggle />
          </header>
          <div className="flex font-poppins flex-1 flex-col gap-4 p-4">
            <ContentComponent />
          </div>
        </SidebarInset>
      </div>
    </SidebarProvider>
  )
}
