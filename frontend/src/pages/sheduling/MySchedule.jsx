

import React, { useState, useEffect } from 'react'
import { format, parse, addDays, isToday } from 'date-fns'
import { fetchData } from '@/hooks/FetchData'
import { useToast } from '@/hooks/use-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog"
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ChevronLeft, ChevronRight, Calendar, Clock, CheckCircle2, XCircle, BellRing, AlertCircle, Trash2 } from 'lucide-react'
import { RequestList } from './ScheduleRequests' 
import { RequestLists } from './RequestLists'
import { DateChange } from '@/components/page/scheduling/DateChange'

export const MySchedule = () => {
  const token = JSON.parse(localStorage.getItem('jwt'));
  const [schedules, setSchedules] = useState([])
  const [requests, setRequests] = useState([])
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [currentDate, setCurrentDate] = useState(new Date())
  const [isRequestDialogOpen, setIsRequestDialogOpen] = useState(false)
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false)
  const [deleteReason, setDeleteReason] = useState('')
  const [scheduleToDelete, setScheduleToDelete] = useState(null)
  const [isDialogOpen, setIsDialogOpen] = useState(false);

  let req = 0;
  for (let index = 0; index < requests.length; index++) {
    if(!requests[index].is_filled && requests[index].is_eligible) {
      req++;
    }
  }
  
  const { toast } = useToast()

  useEffect(() => {
    fetchSchedule(format(currentDate, 'yyyy-MM-dd'))
    fetchRequests();
    fetchHistory();
  }, [currentDate])

  const fetchSchedule = async (date) => {
    setLoading(true)
    try {
      const token = JSON.parse(localStorage.getItem('jwt'))
      const data = await fetchData(`schedule/employee-schedule/${date}/`, token, 'GET')
      const formattedSchedules = data.map(schedule => ({
        id: schedule.id,
        name: schedule.shift.name,
        start: parse(schedule.shift.start_time, 'HH:mm:ss', new Date()),
        end: parse(schedule.shift.end_time, 'HH:mm:ss', new Date()),
        punchIn: schedule.punch_in ? parse(schedule.punch_in, 'HH:mm:ss', new Date()) : null,
        punchOut: schedule.punch_out ? parse(schedule.punch_out, 'HH:mm:ss', new Date()) : null,
      }))
      setSchedules(formattedSchedules)
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to fetch schedule data.',
        variant: 'destructive',
      })
    } finally {
      setLoading(false)
    }
  }

  const handleDeleteRequest = (id) => {
    setScheduleToDelete(id)
    setIsDeleteDialogOpen(true)
  }

  const handleDelete = async () => {
    if (!scheduleToDelete || !deleteReason.trim()) return

    try {
      await fetchData(`schedule/cancel-request/`, token, 'POST', {
        schedule: scheduleToDelete,
        reason: deleteReason.trim()
      })
      fetchHistory();
      toast({
        title: 'Success',
        description: 'Cancel request sent successfully.',
        variant: 'success',
      })
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to send delete request.',
        variant: 'destructive',
      })
    } finally {
      setIsDeleteDialogOpen(false)
      setDeleteReason('');
      setScheduleToDelete(null)
    }
  }

  const fetchRequests = async () => {
    try {
      const data = await fetchData('schedule/schedule-request/', token, 'GET')
      setRequests(data)
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to fetch request data.',
        variant: 'destructive',
      })
    }
  }

  const fetchHistory = async () => {
    try {
      const data = await fetchData('schedule/cancel-request/', token, 'GET')
      setHistory(data);
    } catch (error) {
      console.log(error);
      toast({
        title: 'Error',
        description: 'Failed to fetch History.',
        variant: 'destructive',
      })
    }
  }

  const handleDateChange = (amount) => {
    setCurrentDate(prevDate => addDays(prevDate, amount))
  }

  const renderShiftStatus = (schedule) => {
    const now = new Date()
    const start = new Date(currentDate.setHours(schedule.start.getHours(), schedule.start.getMinutes()))
    const end = new Date(currentDate.setHours(schedule.end.getHours(), schedule.end.getMinutes()))

    if (now < start) {
      return <Badge variant="secondary">Upcoming</Badge>
    } else if (now >= start && now <= end) {
      return <Badge variant="success">In Progress</Badge>
    } else {
      return <Badge variant="outline">Completed</Badge>
    }
  }

  const handleAcceptRequest = async (requestId) => {
    try {
      await fetchData(`schedule/schedule-request/${requestId}/`, token, 'PATCH')
      toast({
        title: 'Success',
        description: 'Request accepted successfully.',
      })
      fetchRequests()
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to accept request.',
        variant: 'destructive',
      })
    }
  }

  return (
    <TooltipProvider>
      <div className="min-h-screen">
        <div className="max-w-7xl mx-auto px-4 py-8">
          <div className="mb-8">
            <div className="flex flex-col md:flex-row justify-between items-center gap-4">
              <h1 
                className="text-3xl font-bold text-primary bg-clip-text"
                initial={{ opacity: 0, y: -20 }}
                animate={{ opacity: 1, y: 0 }}
              >
                My Schedule
              </h1>
              <div className="flex items-center gap-4">
                <Button
                  variant="outline"
                  onClick={() => setCurrentDate(new Date())}
                  className={`${isToday(currentDate) ? 'bg-primary text-primary-foreground' : ''} 
                    shadow-sm hover:shadow-md transition-all duration-300`}
                >
                  <Calendar className="mr-2 h-4 w-4" />
                  Today
                </Button>
                <Button className="relative shadow-sm hover:shadow-md transition-all duration-300"  
                onClick={() => setIsDialogOpen(true)}><Trash2 /> 
                Cancel requests {history.length > 0 && (
                    <Badge
                      variant="destructive"
                      className="absolute -top-2 -right-2 flex items-center justify-center w-5 h-5 text-xs rounded-full"
                    >
                      {history.length}
                    </Badge>
                  )}</Button>
                <Button
                  variant="outline"
                  onClick={() => setIsRequestDialogOpen(true)}
                  className="relative shadow-sm hover:shadow-md transition-all duration-300"
                >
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
            <DateChange dates={true} handleDateChange={handleDateChange} currentDate={currentDate} token={token} />
          </div>

          <div className="relative">
            <div className="absolute inset-0 bg-grid-primary/5 [mask-image:linear-gradient(0deg,transparent,black)] dark:bg-grid-secondary/5" />
            <ScrollArea className="h-[calc(100vh-16rem)] px-2">
              <AnimatePresence mode="wait">
                {loading ? (
                  <div
                    key="loading"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6"
                  >
                    {Array(6).fill().map((_, index) => (
                      <Card key={index} className="backdrop-blur-sm bg-white/50 dark:bg-gray-800/50 border-0 shadow-xl">
                        <CardContent className="p-6">
                          <div className="space-y-4">
                            <Skeleton className="h-6 w-3/4" />
                            <Skeleton className="h-4 w-1/2" />
                            <div className="flex justify-between items-center gap-4">
                              <Skeleton className="h-4 w-1/3" />
                              <Skeleton className="h-4 w-1/3" />
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                ) : schedules.length > 0 ? (
                  <div
                    key="schedules"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="grid grid-cols-2 gap-6"
                  >
                    {schedules.map((schedule) => (
                      <div
                        key={schedule.id}
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -20 }}
                        whileHover={{ scale: 1.02 }}
                        transition={{ duration: 0.2 }}
                      >
                        <Card className="backdrop-blur-sm bg-white/50 dark:bg-gray-800/50 border ">
                          <CardContent className="p-6">
                            <div className="flex justify-between items-start mb-4">
                              <h3 className="text-xl font-semibold bg-gradient-to-r from-primary to-primary/60 bg-clip-text text-transparent">
                                {schedule.name}
                              </h3>
                              <Button onClick={() => handleDeleteRequest(schedule.id)} variant="destructive">
                                <Trash2 className="mr-2 h-4 w-4" />
                                Cancel Request
                              </Button>
                            </div>
                            <div className="space-y-4">
                              <p className="text-sm text-muted-foreground flex items-center">
                                <Clock className="mr-2 h-4 w-4 text-primary" />
                                {format(schedule.start, 'h:mm a')} - {format(schedule.end, 'h:mm a')}
                              </p>
                              <div className="grid grid-cols-2 gap-4">
                                <div className="flex items-center py-2 rounded-lg bg-background/50">
                                  {schedule.punchIn ? (
                                    <CheckCircle2 className="text-success mr-2 h-4 w-4" />
                                  ) : (
                                    <XCircle className="text-destructive mr-2 h-4 w-4" />
                                  )}
                                  <span className="text-sm font-medium">
                                    {schedule.punchIn ? format(schedule.punchIn, 'h:mm a') : 'Not Punched In'}
                                  </span>
                                </div>
                                <div className="flex items-center p-2 rounded-lg bg-background/50">
                                  {schedule.punchOut ? (
                                    <CheckCircle2 className="text-success mr-2 h-4 w-4" />
                                  ) : (
                                    <XCircle className="text-destructive mr-2 h-4 w-4" />
                                  )}
                                  <span className="text-sm font-medium">
                                    {schedule.punchOut ? format(schedule.punchOut, 'h:mm a') : 'Not Punched Out'}
                                  </span>
                                </div>
                              </div>
                            </div>
                          </CardContent>
                        </Card>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div
                    key="no-schedules"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="flex flex-col items-center justify-center h-[400px] text-center"
                  >
                    <div className="rounded-full bg-primary/10 p-6 mb-4">
                      <AlertCircle className="h-12 w-12 text-primary" />
                    </div>
                    <h3 className="text-xl font-semibold mb-2">No Schedules Found</h3>
                    <p className="text-muted-foreground">
                      There are no scheduled shifts for this day.
                    </p>
                  </div>
                )}
              </AnimatePresence>
            </ScrollArea>
          </div>
        </div>

        <Dialog open={isRequestDialogOpen} onOpenChange={setIsRequestDialogOpen}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>Schedule Requests</DialogTitle>
              <DialogDescription>Review and manage schedule requests</DialogDescription>
            </DialogHeader>
            <RequestList requests={requests} onAccept={handleAcceptRequest} />
          </DialogContent>
        </Dialog>

        <RequestLists requests={history} isRequestDialogOpen={isDialogOpen} setIsRequestDialogOpen={setIsDialogOpen} actions={false} />

        <Dialog open={isDeleteDialogOpen} onOpenChange={setIsDeleteDialogOpen}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Cancel Shift Request</DialogTitle>
              <DialogDescription>Please provide a reason for cancelling this shift request.</DialogDescription>
            </DialogHeader>
            <div className="grid gap-4 py-4">
              <div className="flex items-center gap-4">
                <Label htmlFor="reason" className="text-right">
                  Reason
                </Label>
                <Input
                  id="reason"
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  className="w-full"
                />
              </div>
            </div>
            <DialogFooter>
              <Button type="button" variant="secondary" onClick={() => setIsDeleteDialogOpen(false)}>
                Cancel
              </Button>
              <Button type="button" variant="destructive" onClick={handleDelete}>
                Delete Request
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </TooltipProvider>
  )
}

