import React, { useState, useMemo } from "react"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Input } from "@/components/ui/input"
import { AlertTriangle } from "lucide-react"
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip"
import { ScrollArea } from "@/components/ui/scroll-area"

const AlertIcon = ({ message }) => (
  <TooltipProvider>
    <Tooltip>
      <TooltipTrigger>
        <AlertTriangle className="h-5 w-5 -mb-1 text-red-500 ml-2" />
      </TooltipTrigger>
      <TooltipContent>
        <p>{message}</p>
      </TooltipContent>
    </Tooltip>
  </TooltipProvider>
)

export const AbnormalRecordsDialog = ({ open, onOpenChange, data }) => {
  const [searchTerm, setSearchTerm] = useState("")

  const filteredData = useMemo(() => {
    return data.filter((record) => record.machine.name.toLowerCase().includes(searchTerm.toLowerCase()))
  }, [data, searchTerm])

  const isAbnormal = (value, lower, upper) => {
    return value < lower || value > upper
  }

  const getAlertMessage = (value, lower, upper) => {
    if (value < lower) return "Value is below the lower bound"
    if (value > upper) return "Value is above the upper bound"
    return ""
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold mb-4">Abnormal Records</DialogTitle>
        </DialogHeader>
        <div className="mb-4">
          <Input
            type="text"
            placeholder="Search by machine name..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full"
          />
        </div>
        <ScrollArea className="h-[50vh]">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-[200px]">Machine Name</TableHead>
                <TableHead>Recorded On</TableHead>
                <TableHead>Morning</TableHead>
                <TableHead>Afternoon</TableHead>
                <TableHead>Evening</TableHead>
                <TableHead>Metric</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredData.map((record) => (
                <TableRow key={record.id}>
                  <TableCell className="font-medium">{record.machine.name}</TableCell>
                  <TableCell>{record.recorded_on}</TableCell>
                  <TableCell>
                    {record.morning_value}
                    {isAbnormal(record.morning_value, record.machine.lower_bound, record.machine.upper_bound) && (
                      <AlertIcon
                        message={getAlertMessage(
                          record.morning_value,
                          record.machine.lower_bound,
                          record.machine.upper_bound,
                        )}
                      />
                    )}
                  </TableCell>
                  <TableCell>
                    {record.afternoon_value}
                    {isAbnormal(record.afternoon_value, record.machine.lower_bound, record.machine.upper_bound) && (
                      <AlertIcon
                        message={getAlertMessage(
                          record.afternoon_value,
                          record.machine.lower_bound,
                          record.machine.upper_bound,
                        )}
                      />
                    )}
                  </TableCell>
                  <TableCell>
                    {record.evening_value}
                    {record.evening_value &&
                      isAbnormal(record.evening_value, record.machine.lower_bound, record.machine.upper_bound) && (
                        <AlertIcon
                          message={getAlertMessage(
                            record.evening_value,
                            record.machine.lower_bound,
                            record.machine.upper_bound,
                          )}
                        />
                      )}
                  </TableCell>
                  <TableCell>{record.machine.metric}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </ScrollArea>
      </DialogContent>
    </Dialog>
  )
}

