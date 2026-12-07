

import { useState, useEffect } from "react"
import { fetchData } from "@/hooks/FetchData"
import { useToast } from "@/hooks/use-toast"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Drawer, DrawerClose, DrawerContent, DrawerDescription, DrawerFooter, DrawerHeader, DrawerTitle } from "@/components/ui/drawer"
import { Trash2, Plus, Thermometer, X, Bolt } from 'lucide-react'
import { MachineChart } from "@/components/page/machines/MachineChart"
import { faker } from '@faker-js/faker'
import { MachineCard } from "@/components/page/machines/MachineCard"

export const AllMachines = () => {
  const [machines, setMachines] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedMachine, setSelectedMachine] = useState(null)
  const [chartData, setChartData] = useState(null)
  const [updateValue, setUpdateValue] = useState("")
  const [updateWhen, setUpdateWhen] = useState("");
  const perm = JSON.parse(localStorage.getItem('perm'));
  const [updateData, setUpdateData] = useState(false);
  const machine_condition_metrics = JSON.parse(localStorage.getItem("data")).machine_condition_metrics
  const [newMachine, setNewMachine] = useState({
    name: "",
    upper_bound: 0,
    lower_bound: 0,
    normal_level: 0,
    metric: "",
  })
  const [dialogOpen, setDialogOpen] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const { toast } = useToast()
  const branch = 2
  const token = JSON.parse(localStorage.getItem("jwt"))

  useEffect(() => {
    fetchMachines()
  }, [])

  const fetchMachines = async () => {
    setLoading(true)
    try {
      const data = await fetchData(`restaurant/machine/?branch=${branch}`, token, "GET")
      setMachines(data)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch machines",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }

  const addMachine = async () => {
    try {
      await fetchData(`restaurant/machine/?branch=${branch}`, token, "POST", newMachine)
      toast({
        title: "Success",
        description: "Machine added successfully",
      })
      fetchMachines()
      setDialogOpen(false)
      setNewMachine({
        name: "",
        upper_bound: 0,
        lower_bound: 0,
        normal_level: 0,
        metric: "",
      })
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to add machine",
        variant: "destructive",
      })
    }
  }

  const deleteMachine = async (id) => {
    try {
      await fetchData(`restaurant/machine/${id}/`, token, "DELETE")
      toast({
        title: "Success",
        description: "Machine deleted successfully",
      })
      fetchMachines()
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete machine",
        variant: "destructive",
      })
    }
  }

  const getTemperatureColor = (value, lower, upper, normal) => {
    if (value < lower) return "text-blue-500"
    if (value > upper) return "text-red-500"
    if (value === normal) return "text-green-500"
    return "text-yellow-500"
  }

  const fetchMachineCondition = async (id) => {
    try {
      const data = await fetchData(`restaurant/machine-condition/chart/${id}/`, token, "GET")
      if (data.records.length < 10) {
        const lastDate = data.records.length > 0 
          ? new Date(data.records[data.records.length - 1].recorded_on) 
          : new Date()
        const fakeData = Array.from({ length: 10 - data.records.length }, (_, i) => {
          const date = new Date(lastDate)
          date.setDate(date.getDate() - i - 1)
          return {
            id: data.records.length + i + 1,
            recorded_on: date.toISOString().split('T')[0],
            morning_value: faker.number.int({ min: data.machine.lower_bound, max: data.machine.upper_bound }),
            afternoon_value: faker.number.int({ min: data.machine.lower_bound, max: data.machine.upper_bound }),
            evening_value: faker.number.int({ min: data.machine.lower_bound, max: data.machine.upper_bound }),
          }
        })
        data.records = [...fakeData.reverse(), ...data.records].slice(0, 10)
      }
      setSelectedMachine(data.machine)
      setChartData(data.records)
      setDrawerOpen(true)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch machine condition",
        variant: "destructive",
      })
    }
  }

  const updateMachineCondition = async () => {
    if (!updateValue || !updateWhen) {
      toast({
        title: "Error",
        description: "Please provide both value and time",
        variant: "destructive",
      })
      return
    }
    try {
      await fetchData(`restaurant/machine-condition/${selectedMachine.id}/`, token, "PATCH", {
        when: updateWhen,
        value: Number(updateValue)
      })
      toast({
        title: "Success",
        description: "Machine condition updated successfully",
      })
      fetchMachineCondition(selectedMachine.id)
      setUpdateValue("")
      setUpdateWhen("");
      setUpdateData(false);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to update machine condition",
        variant: "destructive",
      })
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center items-center min-h-screen">
        <div className="w-16 h-16 border-4 border-blue-500 border-solid rounded-full animate-spin border-t-transparent"></div>
      </div>
    )
  }

  return (
    <div className="container mx-auto p-4">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-3xl font-bold">Restaurant Machines</h1>
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            {perm?.machine?.can_create && <Button>
              <Plus className="mr-2 h-4 w-4" /> Add Machine
            </Button>}
          </DialogTrigger>
          <DialogContent className="sm:max-w-[425px]">
            <DialogHeader>
              <DialogTitle>Add New Machine</DialogTitle>
              <DialogDescription>
                Enter the details of the new machine here. Click save when you're done.
              </DialogDescription>
            </DialogHeader>
            <div className="grid gap-4 py-4">
              <div className="items-center gap-4">
                <Label htmlFor="name" className="text-right">
                  Name
                </Label>
                <Input
                  id="name"
                  value={newMachine.name}
                  onChange={(e) => setNewMachine({ ...newMachine, name: e.target.value })}
                  className="col-span-3"
                />
              </div>
              <div className="items-center gap-4">
                <Label htmlFor="upper" className="text-right">
                  Upper Bound
                </Label>
                <Input
                  id="upper"
                  type="number"
                  value={newMachine.upper_bound}
                  onChange={(e) => setNewMachine({ ...newMachine, upper_bound: Number(e.target.value) })}
                  className="col-span-3"
                />
              </div>
              <div className="items-center gap-4">
                <Label htmlFor="lower" className="text-right">
                  Lower Bound
                </Label>
                <Input
                  id="lower"
                  type="number"
                  value={newMachine.lower_bound}
                  onChange={(e) => setNewMachine({ ...newMachine, lower_bound: Number(e.target.value) })}
                  className="col-span-3"
                />
              </div>
              <div className="items-center gap-4">
                <Label htmlFor="normal" className="text-right">
                  Normal Level
                </Label>
                <Input
                  id="normal"
                  type="number"
                  value={newMachine.normal_level}
                  onChange={(e) => setNewMachine({ ...newMachine, normal_level: Number(e.target.value) })}
                  className="col-span-3"
                />
              </div>
              <div className="items-center gap-4">
                <Label htmlFor="metric" className="text-right">
                  Metric
                </Label>
                <Select
                  value={newMachine.metric}
                  onValueChange={(value) => setNewMachine({ ...newMachine, metric: value })}
                >
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Select a metric" />
                  </SelectTrigger>
                  <SelectContent>
                    {machine_condition_metrics&& machine_condition_metrics.map((metric) => (
                      <SelectItem key={metric} value={metric}>
                        {metric}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <DialogFooter>
              <Button type="submit" onClick={addMachine}>
                Save changes
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {machines && machines.map((machine) => (
          <MachineCard all={true} machine={machine} fetchMachineCondition={fetchMachineCondition} deleteMachine={deleteMachine} getTemperatureColor={getTemperatureColor} />
        ))}
      </div>
      <Drawer open={drawerOpen} onOpenChange={setDrawerOpen}>
        <DrawerContent className="">
          <DrawerHeader className="flex justify-between items-center -mt-4 -mb-6">
            <div className="flex w-full justify-between">
              <DrawerTitle className="text-xl font-poppins flex gap-2 my-auto"> <Bolt className="my-auto" /> {selectedMachine?.name}</DrawerTitle>
              <DrawerDescription><Button onClick={() => setUpdateData(!updateData)} className="font-poppins">{(!updateData)?"Update current condition":"Show Analytics"}</Button></DrawerDescription>
            </div>
            <DrawerClose asChild>
              <Button variant="outline" size="icon">
                <X className="h-4 w-4" />
              </Button>
            </DrawerClose>
          </DrawerHeader>
          <div className="p-4">
            {(!updateData) && <MachineChart lower={newMachine.lower_bound} upper={newMachine.upper_bound} normal={newMachine.normal_level} data={chartData} machine={selectedMachine} />}

            {(updateData) && <div className="max-w-3xl m-auto rounded-md border py-6 px-4">
              <h3 className="text-lg font-semibold">Update Current State</h3>
              <div className="mt-6">
                  <Label htmlFor="updateValue" className="mb-2 block">
                    New Value
                  </Label>
                  <Input
                    id="updateValue"
                    type="number"
                    placeholder="Enter new value"
                    value={updateValue}
                    onChange={(e) => setUpdateValue(e.target.value)}
                  />
                <div className="mt-4">
                  <Label htmlFor="updateWhen" className="mb-2 block">
                    Time
                  </Label>
                  <Select value={updateWhen} onValueChange={setUpdateWhen}>
                    <SelectTrigger id="updateWhen">
                      <SelectValue placeholder="Select time" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="morning">Morning</SelectItem>
                      <SelectItem value="afternoon">Afternoon</SelectItem>
                      <SelectItem value="evening">Evening</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <Button className="mt-4 w-full font-semibold" onClick={updateMachineCondition}>
                Update Machine Condition
              </Button>
            </div>}
          </div>
        </DrawerContent>
      </Drawer>
    </div>
  )
}
