import React from 'react'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog"
import { Plus, Trash2, UserCheck, ChevronLeft, ChevronRight, Clock, UserPlus, Search, BellRing, Calendar, Check, X, AlertCircle } from 'lucide-react'
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
  } from "@/components/ui/table"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { format, parseISO, addDays, subDays } from 'date-fns'
import { Badge } from "@/components/ui/badge"
import { Button } from '@/components/ui/button'
import { useToast } from '@/hooks/use-toast'
import { fetchData } from '@/hooks/FetchData'
import { Card } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'



export const RequestLists = ({requests,isRequestDialogOpen, setIsRequestDialogOpen, actions, fetchRequests,fetchScheduleData   }) => {

  const token = JSON.parse(localStorage.getItem('jwt'))


    function createDateFromTimeString(timeString) {
        const [hours, minutes, seconds] = timeString.split(':').map(Number);
        const date = new Date();
        date.setHours(hours, minutes, seconds || 0);
        return date;
      }

  const { toast } = useToast()


      const handleRequestAction = async (requestId, isApproved) => {
        try {
          await fetchData(`schedule/cancel-request/${requestId}/`, token, 'PATCH', {
            is_approved: isApproved
          })
          toast({
            title: 'Success',
            description: `Request ${isApproved ? 'approved' : 'cancelled'} successfully.`,
          })
          fetchRequests();
          fetchScheduleData();
        } catch (error) {
          console.log(error)
          toast({
            title: 'Error',
            description: `Failed to ${isApproved ? 'approve' : 'cancel'} request.`,
            variant: 'destructive',
          })
        }
      }

  return (
    <Dialog open={isRequestDialogOpen} onOpenChange={setIsRequestDialogOpen}>
        <DialogContent className="max-w-4xl">
          <DialogHeader>
            <DialogTitle>Schedule Requests</DialogTitle>
            <DialogDescription>Review and manage schedule requests</DialogDescription>
          </DialogHeader>
          {requests.length>0 ?
          <ScrollArea className="h-[350px] border rounded-md">
          <Table>
            <TableHeader>
              <TableRow>
                {actions && <TableHead>Employee</TableHead>}
                <TableHead>Shift</TableHead>
                <TableHead>Reason</TableHead>
                <TableHead>Status</TableHead>
                {actions && <TableHead>Actions</TableHead>}
              </TableRow>
            </TableHeader>
            <TableBody>
              {requests.map((request) => (
                <TableRow key={request.id}>
                  { actions && <TableCell>
                    <div className="flex items-center space-x-3">
                      <Avatar>
                        <AvatarImage src={request.schedule.employee.profile_photo} />
                        <AvatarFallback>{request.schedule.employee.first_name[0]}{request.schedule.employee.last_name[0]}</AvatarFallback>
                      </Avatar>
                      <div>
                        <div className="font-medium">{request.schedule.employee.first_name} {request.schedule.employee.last_name}</div>
                        <div className="text-sm text-muted-foreground">{request.schedule.employee.employee_id}</div>
                      </div>
                    </div>
                  </TableCell>}
                  <TableCell>
                    <div className="font-medium">{request.schedule.shift.name}</div>
                    <div className="text-sm text-muted-foreground flex items-center">
                      <Clock className="mr-1 h-3 w-3" />
                      {request?.schedule?.shift?.start_time && request?.schedule?.shift?.end_time ? (
                          `${format(createDateFromTimeString(request.schedule.shift.start_time), 'HH:mm')} - 
                          ${format(createDateFromTimeString(request.schedule.shift.end_time), 'HH:mm')}`
                        ) : (
                          'Schedule not available'
                        )}
                    </div>
                  </TableCell>
                  <TableCell>{request.reason}</TableCell>
                  <TableCell>
                    <Badge variant={request.is_approved === null ? "outline" : request.is_approved ? "success" : "destructive"}>
                      {request.is_approved === null ? "Pending" : request.is_approved ? "Accepted" : "Rejected"}
                    </Badge>
                  </TableCell>
                    {(actions && request.is_approved === null) && (
                  <TableCell>
                      <div className="flex space-x-2">
                        <Button size="sm" onClick={() => handleRequestAction(request.id, true)}>
                          <Check className="mr-1 h-3 w-3" /> Approve
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => handleRequestAction(request.id, false)}>
                          <X className="mr-1 h-3 w-3" /> Cancel
                        </Button>
                      </div>
                  </TableCell>
                    )}
                </TableRow>
              ))}
            </TableBody>
          </Table></ScrollArea>:<div
                    key="no-schedules"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="flex flex-col items-center justify-center h-[400px] text-center"
                  >
                    <div className="rounded-full bg-primary/10 p-6 mb-4">
                      <AlertCircle className="h-12 w-12 text-primary" />
                    </div>
                    <h3 className="text-xl font-semibold mb-2">No requests Found</h3>
                    <p className="text-muted-foreground">
                      There are no requests.
                    </p>
                  </div>}
        </DialogContent>
      </Dialog>
  )
}
