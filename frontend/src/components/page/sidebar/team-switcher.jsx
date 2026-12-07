

import * as React from "react"
import { ChefHat, ChefHatIcon, ChevronsUpDown } from 'lucide-react'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar"
import { api } from "@/api"
import { useEffect, useState } from "react"

export function TeamSwitcher() {
  const [teams, setTeams] = useState([]);
  const [activeTeam, setActiveTeam] = useState(null);
  const { isMobile } = useSidebar();
  const jwt = JSON.parse(localStorage.getItem("jwt")) || "";
  const [restaurent, SetRestaurent] = useState({name: "Restaurent"});

  const fetchBranchData = async () => {
    try {
      const response = await fetch(`${api}restaurant/branch/`, {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${jwt}`,
        },
      });


      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      SetRestaurent(data.restaurant);

      if (data.branches && data.branches.length > 0) {
        setTeams(data.branches);
        const storedBranchId = JSON.parse(localStorage.getItem("branch"));
        const initialActiveTeam = storedBranchId
          ? data.branches.find(branch => branch.id === storedBranchId)
          : data.branches[0];
        setActiveTeam(initialActiveTeam);
        localStorage.setItem("branch", JSON.stringify(initialActiveTeam.id));
      }
    } catch (error) {
      console.error("Error fetching branch data:", error);
    }
  };

  useEffect(() => {
    
    fetchBranchData();
  }, [jwt]);

  async function TeamSwitch(team) {
    try {
      localStorage.setItem("branch", JSON.stringify(team.id));
      setActiveTeam(team);
      
      const DataResponse = await fetch(`${api}inventory/add-info/?branch=${team.id}`, {
        method: "GET",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${jwt}`,
        },
      });

      if (!DataResponse.ok) {
        throw new Error(`HTTP error! status: ${DataResponse.status}`);
      }

      const DataData = await DataResponse.json();
      localStorage.setItem('data', JSON.stringify(DataData));

      window.location.reload();
    } catch (error) {
      console.error("Error switching team:", error);
    }
  }

  if (!activeTeam) {
    return <div>Loading...</div>; // Or any loading indicator
  }

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <SidebarMenuButton
              size="lg"
              className="data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground"
            >
              <div className="flex aspect-square size-10 items-center justify-center rounded-lg bg-gradient-to-br bg-primary dark:bg-sidebar-primary text-white shadow-md">
                <ChefHat className="size-6" />
              </div>
              <div className="grid flex-1 text-left text-sm leading-tight">
                <span className="truncate font-varela font-semibold">
                  StockPilot
                </span>
                <span className="truncate text-xs">{activeTeam.location} Branch</span>
              </div>
              <ChevronsUpDown className="ml-auto" />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            className="w-[--radix-dropdown-menu-trigger-width] font-poppins min-w-56 rounded-lg"
            align="start"
            side={isMobile ? "bottom" : "right"}
            sideOffset={4}
          >
            <DropdownMenuLabel className="text-xs text-muted-foreground">
              {restaurent.name}
            </DropdownMenuLabel>
            {teams.map((team, index) => (
              <DropdownMenuItem
                key={team.id}
                onClick={() => TeamSwitch(team)}
                className={`gap-2 my-0.5 ${team.id === activeTeam.id ? 'dark:bg-sidebar-primary font-medium bg-gray-200' : 'text-gray-700 dark:text-slate-300'}`}
              >
                <div className="flex size-6 items-center bg-primary text-white dark:bg-white dark:text-primary justify-center rounded-sm border">
                  <ChefHatIcon className="size-4 shrink-0" />
                </div>
                {team.location} Branch
                <DropdownMenuShortcut>⌘{index + 1}</DropdownMenuShortcut>
              </DropdownMenuItem>
            ))}
            <DropdownMenuSeparator />
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}

