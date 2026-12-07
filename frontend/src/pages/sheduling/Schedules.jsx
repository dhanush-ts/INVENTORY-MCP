

import React, { useState, useEffect } from "react"
import { format, parseISO, addDays, subDays } from "date-fns"
import { motion, AnimatePresence } from "framer-motion"
import { fetchData } from "@/hooks/FetchData"
import { useToast } from "@/hooks/use-toast"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Button } from "@/components/ui/button"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import {
  Plus,
  Trash2,
  UserCheck,
  ChevronLeft,
  ChevronRight,
  Clock,
  UserPlus,
  Search,
  BellRing,
  Calendar,
  Check,
  X,
  TriangleAlert,
  DollarSign,
  Info,
} from "lucide-react"
import { cn } from "@/lib/utils"
import { RequestLists } from "./RequestLists"
import { DateChange } from "@/components/page/scheduling/DateChange"
import { TooltipContent, TooltipTrigger, Tooltip, TooltipProvider } from "@/components/ui/tooltip"

export const Schedules = () => {
  const [scheduleData, setScheduleData] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedShift, setSelectedShift] = useState(null)
  const [selectedEmployeeType, setSelectedEmployeeType] = useState(null)
  const [availableEmployees, setAvailableEmployees] = useState([])
  const [date, setDate] = useState(new Date())
  const [searchQuery, setSearchQuery] = useState("")
  const [isRequestDialogOpen, setIsRequestDialogOpen] = useState(false)
  const [requests, setRequests] = useState([])
  const { toast } = useToast()

  const branch = JSON.parse(localStorage.getItem("branch"))
  const token = JSON.parse(localStorage.getItem("jwt"))

  let req = 0
  for (let index = 0; index < requests.length; index++) {
    if (requests[index].is_approved === null) {
      req++
    }
  }

  useEffect(() => {
    if (date) {
      fetchScheduleData()
      fetchRequests()
    }
  }, [date])

  const fetchScheduleData = async () => {
    if (!date) return
    setLoading(true)
    try {
      const formattedDate = format(date, "yyyy-MM-dd")
      const data = await fetchData(`schedule/branch-schedule/${formattedDate}/?branch=${branch}`, token, "GET")
      setScheduleData(data)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch schedule data",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }

  const fetchRequests = async () => {
    try {
      const data = await fetchData(`schedule/cancel-request/received/?branch=${branch}`, token, "GET")
      setRequests(data)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch request data",
        variant: "destructive",
      })
    }
  }

  const handleDateChange = (amount) => {
    setDate((prevDate) => (amount > 0 ? addDays(prevDate, amount) : subDays(prevDate, Math.abs(amount))))
  }

  const handleDeleteEmployee = async (scheduleId) => {
    try {
      await fetchData(`schedule/employee-schedule/${scheduleId}/`, token, "DELETE")
      toast({
        title: "Success",
        description: "Employee removed from schedule",
      })
      fetchScheduleData()
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to remove employee from schedule",
        variant: "destructive",
      })
    }
  }

  const handleAddEmployee = async (shiftId, employeeType) => {
    setSelectedShift(shiftId)
    setSelectedEmployeeType(employeeType)
    try {
      const formattedDate = format(date, "yyyy-MM-dd")
      const data = await fetchData(
        `schedule/available-employees/${formattedDate}/?shift=${shiftId}&employee_type=${employeeType}`,
        token,
        "GET",
      )
      setAvailableEmployees(data)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch available employees",
        variant: "destructive",
      })
    }
  }

  const handleSelectEmployee = async (employeeId) => {
    try {
      const formattedDate = format(date, "yyyy-MM-dd")
      await fetchData(`schedule/employee-schedule/${formattedDate}/`, token, "POST", {
        shift: selectedShift,
        employee: employeeId,
      })
      toast({
        title: "Success",
        description: "Employee added to schedule",
      })
      fetchScheduleData()
      setSelectedShift(null)
      setSelectedEmployeeType(null)
      setSearchQuery("")
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to add employee to schedule",
        variant: "destructive",
      })
    }
  }

  const handleCreateSchedule = async () => {
    try {
      const formattedDate = format(date, "yyyy-MM-dd")
      await fetchData(`schedule/branch-schedule/${formattedDate}/?branch=${branch}`, token, "POST")
      toast({
        title: "Success",
        description: "Branch schedule created successfully",
      })
      fetchScheduleData()
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to create branch schedule",
        variant: "destructive",
      })
    }
  }

  const handleRequestPeople = async (shift, type) => {
    try {
      const formattedDate = format(date, "yyyy-MM-dd")
      await fetchData(`schedule/schedule-request/?branch=${branch}`, token, "POST", {
        date: formattedDate,
        shift: shift,
        employee_type: type,
      })
      toast({
        title: "Request Sent",
        description: "A request for additional staff has been sent.",
      })
    } catch (e) {
      toast({
        title: "Error",
        description: "Failed to send request for additional staff",
        variant: "destructive",
      })
    }
  }

  const handleDeleteSchedule = async () => {
    try {
      await fetchData(`schedule/branch-schedule/${format(date, "yyyy-MM-dd")}/?branch=${branch}`, token, "DELETE")

      toast({
        title: "Success",
        description: "Branch schedule deleted successfully",
      })

      setScheduleData([])
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete branch schedule",
        variant: "destructive",
      })
    }
  }

  const filteredAvailableEmployees = availableEmployees.filter((employee) =>
    `${employee.first_name} ${employee.last_name}`.toLowerCase().includes(searchQuery.toLowerCase()),
  )

  if (loading) {
    return (
      <div className="flex justify-center items-center min-h-[400px]">
        <div className="w-16 h-16 border-4 border-primary border-solid rounded-full animate-spin border-t-transparent"></div>
      </div>
    )
  }

  const employeeTypes = [...new Set(scheduleData.flatMap((shift) => shift.summary.map((s) => s.employee_type)))]

  const EmployeeCard = ({ employee, handleDeleteEmployee }) => (
    <Popover>
      <PopoverTrigger asChild>
        <motion.div
          key={employee.id}
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 10 }}
          className={cn(
            "flex items-center justify-between p-2 rounded-lg",
            "bg-accent/50 hover:bg-accent",
            "transition-all duration-200 ease-in-out",
            "shadow-sm hover:shadow-md cursor-pointer",
          )}
        >
          <div className="flex items-center gap-2">
            <Avatar className="h-6 w-6 border-2 border-background">
              <AvatarImage src={employee.profile_photo} />
              <AvatarFallback className="text-xs font-semibold bg-primary text-primary-foreground">
                {employee.first_name[0]}
                {employee.last_name[0]}
              </AvatarFallback>
            </Avatar>
            <div className="text-xs font-medium truncate max-w-[100px]">
              {employee.first_name} {employee.last_name}
            </div>
          </div>
          <Info className="h-4 w-4 text-muted-foreground" />
        </motion.div>
      </PopoverTrigger>
      <PopoverContent className="w-80" side="right" align="start">
        <div className="space-y-4">
          <div className="flex items-center space-x-4">
            <Avatar className="h-16 w-16">
              <AvatarImage src={employee.profile_photo} />
              <AvatarFallback className="text-2xl font-semibold bg-primary text-primary-foreground">
                {employee.first_name[0]}
                {employee.last_name[0]}
              </AvatarFallback>
            </Avatar>
            <div>
              <h3 className="font-semibold text-lg">
                {employee.first_name} {employee.last_name}
              </h3>
              <p className="text-sm text-muted-foreground">{employee.employee_id}</p>
            </div>
          </div>
          <div className="space-y-2">
            <div className="flex justify-between">
              <span className="text-sm font-medium">Working Hours (This Week):</span>
              <span className="text-sm">{employee.this_week_working_hours.toFixed(2)} hrs</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm font-medium">Total pay for this shift :</span>
              <span className="text-sm">$ {employee.pay.toFixed(2)}</span>
            </div>
            {employee.this_week_working_hours > 60 && (
              <div className="flex items-center space-x-2 text-destructive">
                <TriangleAlert className="h-4 w-4" />
                <span className="text-sm font-medium">Overtime Alert</span>
              </div>
            )}
          </div>
          <div className="flex justify-end space-x-2">
            <Button variant="destructive" className="font-semibold" onClick={() => handleDeleteEmployee(employee.schedule_id)}>
              Remove from Shift
            </Button>
          </div>
        </div>
      </PopoverContent>
    </Popover>
  )

  return (
    <div className="p-6 bg-gradient-to-b from-background to-background/50 min-h-screen">
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between mb-4 gap-4">
        <h1 className="text-3xl my-auto font-bold text-primary">Branch Schedule</h1>
        <div className="flex mb-4">
          <DateChange currentDate={date} handleDateChange={handleDateChange} className="-mt-2" />
        </div>
        <div className="flex items-center space-x-4">
          {scheduleData.length !== 0 && (
            <Button onClick={handleDeleteSchedule} variant="destructive" className="mr-4">
              Delete Schedule
            </Button>
          )}
          <Button onClick={() => setIsRequestDialogOpen(true)} className="relative flex items-center">
            <BellRing className="mr-2 h-4 w-4" />
            Requests
            {req > 0 && (
              <Badge
                variant="destructive"
                className="absolute -top-2 -right-2 flex items-center justify-center w-5 h-5 text-xs rounded-full"
              >
                {req}
              </Badge>
            )}
          </Button>
        </div>
      </div>

      {scheduleData.length === 0 ? (
        <div>
          <Button onClick={handleCreateSchedule}>
            Create Schedule
            <Plus className="ml-2 h-4 w-4" />
          </Button>
        </div>
      ) : (
        <div className="rounded-xl border shadow-lg bg-card overflow-hidden transition-all duration-200 hover:shadow-xl">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/50 divide-x divide-border">
                <TableHead className="w-[200px] font-bold text-lg"></TableHead>
                {employeeTypes.map((type) => (
                  <TableHead key={type} className="text-center font-bold text-lg capitalize py-4 w-[200px]">
                    {type}s
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {scheduleData.map((shift) => (
                <TableRow key={shift.shift.id} className="group hover:bg-accent/5 divide-x divide-border">
                  <TableCell className="font-medium w-[200px]">
                    <div className="flex flex-col items-center justify-center h-full text-center">
                      <div className="font-bold text-lg text-primary">{shift.shift.name}</div>
                      <div
                        style={{ fontSize: "13px" }}
                        className="mt-4 text-muted-foreground items-center gap-2 text-left"
                      >
                        <span className="flex-1">
                          Begin: {format(new Date(`2000-01-01T${shift.shift.start_time}`), " h:mm a")}
                        </span>{" "}
                        <br />
                        <span className="flex-1">
                          Finish: {format(new Date(`2000-01-01T${shift.shift.end_time}`), "h:mm a")}
                        </span>
                      </div>
                      <span className="font-light mt-4">
                        Estimated Pay : <span className="font-semibold">$ {shift.shift.estimated_pay.toFixed(2)}</span>
                      </span>
                    </div>
                  </TableCell>
                  {employeeTypes.map((type) => {
                    const summary = shift.summary.find((s) => s.employee_type === type)
                    const employees = shift.scheduled_employees[type] || []
                    return (
                      <TableCell key={type} className="align-top group-hover:bg-accent/5 p-0 w-[200px]">
                        <div className="p-2">
                          <div className="flex justify-between items-center mb-2">
                            <Badge
                              variant={summary.assigned < summary.required ? "destructive" : "secondary"}
                              className="text-xs px-2 py-1"
                            >
                              {summary.assigned}/{summary.required}
                            </Badge>
                            {summary.assigned < summary.required && (
                              <Popover>
                                <PopoverTrigger asChild>
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    className="text-xs"
                                    onClick={() => handleAddEmployee(shift.shift.id, type)}
                                  >
                                    <UserPlus className="h-3 w-3 mr-1" />
                                    Add {type}
                                  </Button>
                                </PopoverTrigger>
                                <PopoverContent className="w-80" side="right" align="start">
                                  <div className="space-y-4">
                                    <div className="flex justify-between items-center">
                                      <h3 className="font-semibold">Available {type}s</h3>
                                      <Button
                                        variant="outline"
                                        size="sm"
                                        className="text-xs"
                                        onClick={() => handleRequestPeople(shift.shift.id, type)}
                                      >
                                        <UserPlus className="h-3 w-3 mr-1" />
                                        Request
                                      </Button>
                                    </div>
                                    <div className="flex items-center space-x-2">
                                      <Search className="w-4 h-4 opacity-50" />
                                      <Input
                                        placeholder="Search employees..."
                                        value={searchQuery}
                                        onChange={(e) => setSearchQuery(e.target.value)}
                                        className="h-8"
                                      />
                                    </div>
                                    <ScrollArea className="h-[200px]">
                                      {filteredAvailableEmployees.map((employee) => (
                                        <div
                                          key={employee.id}
                                          className="flex items-center justify-between p-2 hover:bg-accent rounded-md"
                                        >
                                          <div className="flex items-center space-x-2">
                                            <Avatar className="h-8 w-8">
                                              <AvatarImage src={employee.profile_photo} />
                                              <AvatarFallback>
                                                {employee.first_name[0]}
                                                {employee.last_name[0]}
                                              </AvatarFallback>
                                            </Avatar>
                                            <div>
                                              <p className="text-sm font-medium">
                                                {employee.first_name} {employee.last_name}
                                              </p>
                                              <p className="text-xs text-muted-foreground">{employee.employee_id}</p>
                                            </div>
                                          </div>
                                          <Button size="sm" onClick={() => handleSelectEmployee(employee.id)}>
                                            Add
                                          </Button>
                                        </div>
                                      ))}
                                    </ScrollArea>
                                  </div>
                                </PopoverContent>
                              </Popover>
                            )}
                          </div>
                          <ScrollArea className="h-[120px] w-full pr-4">
                            <AnimatePresence>
                              <div className="space-y-2">
                                {employees.map((employee) => (
                                  <EmployeeCard
                                    key={employee.id}
                                    employee={employee}
                                    handleDeleteEmployee={handleDeleteEmployee}
                                  />
                                ))}
                              </div>
                            </AnimatePresence>
                          </ScrollArea>
                        </div>
                      </TableCell>
                    )
                  })}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <RequestLists
        requests={requests}
        isRequestDialogOpen={isRequestDialogOpen}
        setIsRequestDialogOpen={setIsRequestDialogOpen}
        actions={true}
        fetchRequests={fetchRequests}
        fetchScheduleData={fetchScheduleData}
      />
    </div>
  )
}

export default Schedules

