import React, { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { ChevronsUpDown, CreditCard, LogOut, Key, User, Edit, Check, X, Users, DollarSign, Mail, Phone, BadgeIcon, Clock } from "lucide-react"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem, useSidebar } from "@/components/ui/sidebar"
import { useToast } from "@/hooks/use-toast"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from "@/components/ui/select"
import { fetchData } from "@/hooks/FetchData"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog"
import { Badge } from "@/components/ui/badge"
import { ChangePasswordDialog } from "./ChangePassword"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Card, CardContent } from "@/components/ui/card"

export const NavUser = () => {
  const { isMobile } = useSidebar()
  const navi = useNavigate()
  const [owner, setOwner] = useState(false)
  const [isChangePasswordOpen, setIsChangePasswordOpen] = useState(false)
  const [isAddEmployeeOpen, setIsAddEmployeeOpen] = useState(false)
  const [isAddBranchOpen, setIsAddBranchOpen] = useState(false)
  const [employeeData, setEmployeeData] = useState({
    employee_type: "",
    first_name: "",
    last_name: "",
    mobile_number: "",
    employee_id: "",
  })
  const [perm, setPerm] = useState({})
  const [addBranchFormData, setAddBranchFormData] = useState({
    location: "",
    address: "",
    contact_number: "",
    photo: null,
  })
  const { toast } = useToast()

  const [profileData, setProfileData] = useState({})
  const [localData, setLocalData] = useState({})
  const [employeeTypes, setEmployeeTypes] = useState([])
  const [token, setToken] = useState("")
  const [branch, setBranch] = useState("")
  const [isSalaryOpen, setIsSalaryOpen] = useState(false)
  const [isEmpOpen, setIsEmpOpen] = useState(false)
  const [salaryData, setSalaryData] = useState([])
  const [editingSalary, setEditingSalary] = useState(null)
  const [empData, setEmpData] = useState([])

  // New state for "View My Salary" feature
  const [isSalarySummaryOpen, setIsSalarySummaryOpen] = useState(false)
  const [earningData, setEarningData] = useState(null)
  const [expandedDates, setExpandedDates] = useState({})

  useEffect(() => {
    try {
      setOwner(localStorage.getItem("user_type") === "owner")
      setPerm(JSON.parse(localStorage.getItem("perm") || "{}"))
      setProfileData(JSON.parse(localStorage.getItem("profile") || "{}"))
      setLocalData(JSON.parse(localStorage.getItem("data") || "{}"))
      setToken(JSON.parse(localStorage.getItem("jwt") || ""))
      setBranch(JSON.parse(localStorage.getItem("branch") || ""))
    } catch (error) {
      console.error("Error parsing localStorage data:", error)
      toast({
        title: "Error",
        description: "There was an error loading your data. Please try logging in again.",
        variant: "destructive",
      })
    }
  }, [toast])

  useEffect(() => {
    setEmployeeTypes(localData.employee_types || [])
  }, [localData])

  useEffect(() => {
    const fetchSalary = async () => {
      try {
        const response = await fetchData(`restaurant/emp-pay/?branch=${branch}`, token, "GET")
        setSalaryData(response)
      } catch (e) {
        console.error(e)
        toast({
          title: "Error",
          description: "Failed to fetch salary data",
          variant: "destructive",
        })
      }
    }
    if (isSalaryOpen && branch && token) {
      fetchSalary()
    }
  }, [isSalaryOpen, branch, token, toast])

  useEffect(() => {
    const fetchEmp = async () => {
      try {
        const response = await fetchData(`user/employee/?branch=${branch}`, token, "GET")
        console.table(response)
        setEmpData(response)
      } catch (e) {
        console.error(e)
        toast({
          title: "Error",
          description: "Failed to fetch list of all employees",
          variant: "destructive",
        })
      }
    }
    if (isEmpOpen && branch && token) {
      fetchEmp()
    }
  }, [isEmpOpen, branch, token, toast])

  // Fetch earning data when the salary summary modal opens
  useEffect(() => {
    if (isSalarySummaryOpen && !earningData) {
      fetchEarningData()
    }
  }, [isSalarySummaryOpen])

  const fetchEarningData = async () => {
    try {
      const response = await fetchData('schedule/employee-earning/', token, 'GET')
      console.log('Fetched earning data:', response)
      setEarningData(response)  
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch earning data",
        variant: "destructive",
      })
    }
  }

  const handleEditSalary = (id) => {
    setEditingSalary(id)
  }

  const handleSaveSalary = async (id) => {
    const salaryToUpdate = salaryData.find((salary) => salary.id === id)
    try {
      await fetchData(`restaurant/emp-pay/${id}/`, token, "PATCH", {
        pay_per_hour: salaryToUpdate.pay_per_hour,
        overtime_extra_pay_percent: salaryToUpdate.overtime_extra_pay_percent,
      })
      setEditingSalary(null)
      toast({
        title: "Success",
        description: "Salary updated successfully",
      })
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to update salary",
        variant: "destructive",
      })
    }
  }

  const getBadgeColor = (type) => {
    const colors = {
      manager: "bg-red-500 hover:bg-red-600",
      supervisor: "bg-yellow-500 hover:bg-yellow-600",
      cashier: "bg-green-500 hover:bg-green-600",
      cook: "bg-blue-500 hover:bg-blue-600",
    }
    return colors[type] || "bg-gray-500 hover:bg-gray-600"
  }

  const [searchTerm, setSearchTerm] = useState("")

  const getInitials = (firstName, lastName) => {
    return `${firstName[0]}${lastName[0]}`
  }

  const filteredEmployees = empData.filter(
    (emp) =>
      emp.first_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      emp.last_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      emp.employee_id.toLowerCase().includes(searchTerm.toLowerCase()),
  )

  const handleSalaryChange = (id, field, value) => {
    setSalaryData((prevData) =>
      prevData.map((salary) => (salary.id === id ? { ...salary, [field]: Number.parseFloat(value) } : salary)),
    )
  }

  const validateSalary = (field, value) => {
    if (field === "pay_per_hour") {
      return value >= 0
    } else if (field === "overtime_extra_pay_percent") {
      return value >= 0 && value <= 100
    }
    return true
  }

  function handleLogout() {
    localStorage.clear()
    navi("/login")
  }

  function handleInputChange(e) {
    const { name, value } = e.target
    setEmployeeData((prev) => ({ ...prev, [name]: value }))
  }

  function handleEmployeeTypeChange(value) {
    setEmployeeData((prev) => ({ ...prev, employee_type: value }))
  }

  function handleAddBranchInputChange(e) {
    const { name, value, type } = e.target
    if (type === "file") {
      const fileList = e.target.files
      if (fileList) {
        setAddBranchFormData((prev) => ({ ...prev, [name]: fileList[0] }))
      }
    } else {
      setAddBranchFormData((prev) => ({ ...prev, [name]: value }))
    }
  }

  async function handleAddEmployee(e) {
    e.preventDefault()
    try {
      const response = await fetchData(`user/employee/?branch=${branch}`, token, "POST", employeeData)
      toast({
        title: "Success",
        description: "Employee added successfully",
      })
      window.location.reload();
      setIsAddEmployeeOpen(false)
      setEmployeeData({
        employee_type: "",
        first_name: "",
        last_name: "",
        mobile_number: "",
        employee_id: "",
      })
    } catch (error) {
      toast({
        title: "Error",
        description: error.message,
        variant: "destructive",
      })
    }
  }

  async function handleAddBranch() {
    try {
      const response = await fetchData("restaurant/branch/", token, "POST", addBranchFormData)
      if (response.success) {
        setAddBranchFormData({
          location: "",
          address: "",
          contact_number: "",
          photo: null,
        })
        toast({
          title: "Success",
          description: "Branch added successfully",
        })
      }
      window.location.reload();
      setIsAddBranchOpen(false)
      window.location.reload()
    } catch (e) {
      console.error(e)
      toast({
        title: "Error",
        description: "Failed to add branch",
        variant: "destructive",
      })
    }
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
              <Avatar className="h-8 w-8 rounded-lg">
                <AvatarImage src={profileData.profile_photo} alt={profileData.first_name} />
                <AvatarFallback className="rounded-lg">
                  {profileData.first_name?.charAt(0)}
                  {profileData.last_name?.charAt(0)}
                </AvatarFallback>
              </Avatar>
              <div className="grid flex-1 text-left text-sm leading-tight">
                <span className="truncate font-semibold">
                  {profileData.first_name} {profileData.last_name}
                </span>
                <span className="truncate text-xs">{profileData.email ?? "fallback@gmail.com"}</span>
              </div>
              <ChevronsUpDown className="ml-auto size-4" />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            className="w-[--radix-dropdown-menu-trigger-width] min-w-72 rounded-lg"
            side={isMobile ? "bottom" : "right"}
            align="end"
            sideOffset={4}
          >
            <DropdownMenuLabel className="p-0 font-normal">
              <div className="flex items-center gap-2 px-1 py-1.5 text-left text-sm">
                <Avatar className="h-12 w-12 rounded-lg">
                  <AvatarImage src={profileData.profile_photo} alt={profileData.first_name} />
                  <AvatarFallback className="rounded-lg">
                    {profileData.first_name?.charAt(0)}
                    {profileData.last_name?.charAt(0)}
                  </AvatarFallback>
                </Avatar>
                <div className="grid flex-1 text-left text-sm leading-tight">
                  <span className="truncate font-semibold text-base">
                    {profileData.first_name} {profileData.last_name}
                  </span>
                  <span className="truncate text-xs">{profileData.email ?? "fallback@gmail.com"}</span>
                </div>
              </div>
            </DropdownMenuLabel>
            <DropdownMenuGroup>
              {owner && (
                <DropdownMenuItem onSelect={() => setIsAddBranchOpen(true)}>
                  <CreditCard className="mr-2 h-4 w-4" />
                  <span>Add Branch</span>
                </DropdownMenuItem>
              )}
              {owner && (
                <DropdownMenuItem onSelect={() => setIsAddEmployeeOpen(true)}>
                  <User className="mr-2 h-4 w-4" />
                  <span>Add Employee</span>
                </DropdownMenuItem>
              )}
              {(perm.employee_pay?.can_update) && (
                <DropdownMenuItem onSelect={() => setIsSalaryOpen(true)}>
                  <DollarSign className="mr-2 h-4 w-4" />
                  <span>Update Salary</span>
                </DropdownMenuItem>
              )}
              {(perm.available_employees?.can_read) && (
                <DropdownMenuItem onSelect={() => setIsEmpOpen(true)}>
                  <Users className="mr-2 h-4 w-4" />
                  <span>All Employees</span>
                </DropdownMenuItem>
              )}
              <DropdownMenuItem onSelect={() => setIsChangePasswordOpen(true)}>
                <Key className="mr-2 h-4 w-4" />
                <span>Change Password</span>
              </DropdownMenuItem>
              {(!owner) && <DropdownMenuItem onSelect={() => setIsSalarySummaryOpen(true)}>
                <DollarSign className="mr-2 h-4 w-4" />
                <span>View My Salary</span>
              </DropdownMenuItem>}
              <DropdownMenuSeparator />
            </DropdownMenuGroup>
            <DropdownMenuItem onClick={handleLogout}>
              <LogOut className="mr-2 h-4 w-4" />
              <span>Log out</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
      <ChangePasswordDialog open={isChangePasswordOpen} onOpenChange={setIsChangePasswordOpen} />
      <Dialog open={isAddEmployeeOpen} onOpenChange={setIsAddEmployeeOpen }>
        <DialogContent className="sm:max-w-[425px]" onInteractOutside={(e) => e.preventDefault()} >
          <DialogHeader>
            <DialogTitle>Add Employee</DialogTitle>
            <DialogDescription>Enter the details of the new employee.</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleAddEmployee} className="grid gap-4">
            <div className="grid gap-2">
              <Label htmlFor="employee_type">Employee Type</Label>
              <Select onValueChange={handleEmployeeTypeChange} value={employeeData.employee_type}>
                <SelectTrigger>
                  <SelectValue placeholder="Select employee type" />
                </SelectTrigger>
                <SelectContent>
                  {employeeTypes.map((type) => (
                    <SelectItem key={type} value={type}>
                      {type}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="first_name">First Name</Label>
              <Input
                id="first_name"
                name="first_name"
                value={employeeData.first_name}
                onChange={handleInputChange}
                placeholder="Enter first name"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="last_name">Last Name</Label>
              <Input
                id="last_name"
                name="last_name"
                value={employeeData.last_name}
                onChange={handleInputChange}
                placeholder="Enter last name"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="mobile_number">Mobile Number</Label>
              <Input
                id="mobile_number"
                name="mobile_number"
                value={employeeData.mobile_number}
                onChange={handleInputChange}
                placeholder="Enter mobile number"
                type="tel"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="employee_id">Employee ID</Label>
              <Input
                id="employee_id"
                name="employee_id"
                value={employeeData.employee_id}
                onChange={handleInputChange}
                placeholder="Enter employee ID"
              />
            </div>
          </form>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => {setIsAddEmployeeOpen(false);window.location.reload();}}>
              Cancel
            </Button>
            <Button type="submit" onClick={handleAddEmployee}>
              Add Employee
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={isAddBranchOpen} onOpenChange={setIsAddBranchOpen}>
        <DialogContent className="sm:max-w-[425px]" onInteractOutside={(e) => e.preventDefault()}>
          <DialogHeader>
            <DialogTitle>Add Branch</DialogTitle>
            <DialogDescription>Enter the details of the new branch.</DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <Label htmlFor="location">Location</Label>
              <Input
                id="location"
                name="location"
                value={addBranchFormData.location}
                onChange={handleAddBranchInputChange}
                placeholder="Enter location"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="address">Address</Label>
              <Input
                id="address"
                name="address"
                value={addBranchFormData.address}
                onChange={handleAddBranchInputChange}
                placeholder="Enter address"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="contact_number">Contact Number</Label>
              <Input
                id="contact_number"
                name="contact_number"
                value={addBranchFormData.contact_number}
                onChange={handleAddBranchInputChange}
                placeholder="Enter contact number"
                type="tel"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="photo">Photo</Label>
              <Input id="photo" name="photo" type="file" accept="image/*" onChange={handleAddBranchInputChange} />
            </div>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => {setIsAddBranchOpen(false);window.location.reload();}}>
              Cancel
            </Button>
            <Button type="submit" onClick={handleAddBranch}>
              Add Branch
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={isSalaryOpen} onOpenChange={setIsSalaryOpen}>
        <DialogContent className="sm:max-w-[700px]" onInteractOutside={(e) => e.preventDefault()}>
          <DialogHeader>
            <DialogTitle className="flex justify-between"><div>Update Salary</div> <Button onClick={() => {setIsSalaryOpen(false);window.location.reload();}} size="icon"><X /></Button></DialogTitle>
            <DialogDescription>Salary data of the employees.</DialogDescription>
          </DialogHeader>
          <Table className="border rounded-md">
            <TableHeader className="bg-gray-200">
              <TableRow>
                <TableHead>Employee Type</TableHead>
                <TableHead>Pay Per Hour</TableHead>
                <TableHead>Overtime Extra Pay (%)</TableHead>
                <TableHead>Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {salaryData.map((salary) => (
                <TableRow key={salary.id}>
                  <TableCell>{salary.employee_type}</TableCell>
                  <TableCell>
                    {editingSalary === salary.id ? (
                      <Input
                        type="number"
                        value={salary.pay_per_hour}
                        onChange={(e) => handleSalaryChange(salary.id, "pay_per_hour", e.target.value)}
                        className="w-24"
                      />
                    ) : (
                      salary.pay_per_hour
                    )}
                  </TableCell>
                  <TableCell>
                    {editingSalary === salary.id ? (
                      <Input
                        type="number"
                        value={salary.overtime_extra_pay_percent}
                        onChange={(e) => handleSalaryChange(salary.id, "overtime_extra_pay_percent", e.target.value)}
                        className="w-24"
                      />
                    ) : (
                      salary.overtime_extra_pay_percent
                    )}
                  </TableCell>
                  <TableCell>
                    {localStorage.getItem("user_type") !== salary.employee_type &&
                      (editingSalary === salary.id ? (
                        <div className="flex space-x-2">
                          <Button
                            size="sm"
                            onClick={() => handleSaveSalary(salary.id)}
                            disabled={
                              !validateSalary("pay_per_hour", salary.pay_per_hour) ||
                              !validateSalary("overtime_extra_pay_percent", salary.overtime_extra_pay_percent)
                            }
                          >
                            <Check className="h-4 w-4" />
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => setEditingSalary(null)}>
                            <X className="h-4 w-4" />
                          </Button>
                        </div>
                      ) : (
                        <Popover>
                          <PopoverTrigger asChild>
                            <Button size="sm" variant="outline">
                              <Edit className="h-4 w-4" />
                            </Button>
                          </PopoverTrigger>
                          <PopoverContent className="w-40">
                            <Button onClick={() => handleEditSalary(salary.id)} className="w-full">
                              Edit
                            </Button>
                          </PopoverContent>
                        </Popover>
                      ))}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </DialogContent>
      </Dialog>
      <Dialog open={isEmpOpen} onOpenChange={setIsEmpOpen}>
        <DialogContent className="sm:max-w-[900px] max-h-[80vh] overflow-y-auto" onInteractOutside={(e) => e.preventDefault()}>
          <DialogHeader>
            <DialogTitle className="flex justify-between"><div>All Employees</div> <Button onClick={() => {setIsEmpOpen(false);window.location.reload();}} size="icon"><X /></Button></DialogTitle>
            <DialogDescription>Get the list of all the employees working in this branch.</DialogDescription>
          </DialogHeader>

          <div className="mb-4">
            <Input
              placeholder="Search by name or employee ID..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredEmployees.map((emp) => (
              <Card key={emp.id} className="hover:shadow-lg transition-shadow">
                <CardContent className="p-4">
                  <div className="flex items-start space-x-4">
                    <Avatar className="h-16 w-16">
                      <AvatarImage src={emp.profile_photo} alt={`${emp.first_name} ${emp.last_name}`} />
                      <AvatarFallback className="text-lg">{getInitials(emp.first_name, emp.last_name)}</AvatarFallback>
                    </Avatar>

                    <div className="flex-1 space-y-2">
                      <div className="flex items-center justify-between">
                        <h3 className="font-semibold text-lg">
                          {emp.first_name} {emp.last_name}
                        </h3>
                        <Badge className={`${getBadgeColor(emp.employee_type)} capitalize`}>{emp.employee_type}</Badge>
                      </div>

                      <div className="space-y-1 text-sm text-muted-foreground">
                        <div className="flex items-center gap-2">
                          <Mail className="h-4 w-4" />
                          <span>{emp.email}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Phone className="h-4 w-4" />
                          <span>{emp.mobile_number}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </DialogContent>
      </Dialog>
      <Dialog open={isSalarySummaryOpen} onOpenChange={setIsSalarySummaryOpen}>
        <DialogContent className="sm:max-w-[600px]" onInteractOutside={(e) => e.preventDefault()}>
        <DialogHeader>
          <DialogTitle>Payroll Summary</DialogTitle>
          {earningData && earningData.daily_details && Array.isArray(earningData.daily_details) && earningData.daily_details.length > 0 && (
            <DialogDescription>
              {`${new Date(earningData.daily_details[0].date).toLocaleDateString()} - ${new Date(earningData.daily_details[earningData.daily_details.length - 1].date).toLocaleDateString()}`}
            </DialogDescription>
          )}
        </DialogHeader>
          {earningData ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <Card>
                  <CardContent className="flex items-center space-x-4 p-4">
                    <Clock className="h-8 w-8 text-orange-500" />
                    <div>
                      <p className="text-sm font-medium">Total Hours</p>
                      <p className="text-2xl font-bold">{earningData.total_hours} hours</p>
                      <p className="text-sm text-muted-foreground">+{earningData.overtime_hours} overtime</p>
                    </div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="flex items-center space-x-4 p-4">
                    <DollarSign className="h-8 w-8 text-orange-500" />
                    <div>
                      <p className="text-sm font-medium">Total Pay</p>
                      <p className="text-2xl font-bold">${earningData.total_pay.toFixed(2)}</p>
                      <p className="text-sm text-muted-foreground">${earningData.overtime_pay.toFixed(2)} overtime</p>
                    </div>
                  </CardContent>
                </Card>
              </div>
              <div className="space-y-2">
                {earningData.daily_details.map((detail) => (
                  <Card key={detail.date}>
                    <CardContent className="p-4">
                      <div className="flex justify-between items-center">
                        <div>
                          <p className="font-medium">{new Date(detail.date).toLocaleDateString()}</p>
                          <p className="text-sm text-muted-foreground">{detail.hours} hours</p>
                        </div>
                        <div className="text-right">
                          <p className="font-medium">${detail.pay.toFixed(2)}</p>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setExpandedDates((prev) => ({ ...prev, [detail.date]: !prev[detail.date] }))}
                          >
                            <ChevronsUpDown className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                      {expandedDates[detail.date] && (
                        <div className="mt-2 text-sm text-muted-foreground">
                          {/* Placeholder for regular and overtime hours, as they are not provided in the response */}
                          <p>Regular Hours: Not available</p>
                          <p>Overtime Hours: Not available</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
              <Card>
                <CardContent className="p-4 flex justify-between items-center">
                  <p className="font-medium">Grand Total</p>
                  <p className="text-2xl font-bold">${earningData.grand_total_pay.toFixed(2)}</p>
                </CardContent>
              </Card>
            </div>
          ) : (
            <p>Loading...</p>
          )}
        </DialogContent>
      </Dialog>
    </SidebarMenu>
  )
}