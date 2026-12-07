import React from 'react'
import { motion } from 'framer-motion'
import { format, parseISO } from 'date-fns'
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Calendar, Clock, CheckCircle, XCircle, UserCircle2 } from 'lucide-react'

export const RequestList = ({ requests, onAccept }) => {
  return (
    <ScrollArea className="h-[400px] pr-4">
      <div className="space-y-4">{requests.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-[400px] text-center">
            <div className="rounded-full bg-primary/10 p-6 mb-4">
              <Calendar className="h-12 w-12 text-primary" />
            </div>
            <h3 className="text-xl font-semibold mb-2">No Pending Requests</h3>
            <p className="text-muted-foreground">
              There are no schedule requests at this time.
            </p>
          </div>
        ) : (
          requests.map((request) => (
            <motion.div
              key={request.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ duration: 0.3 }}
            >
              <Card className="backdrop-blur-sm bg-white/50 dark:bg-gray-800/50 shadow-lg hover:shadow-xl transition-all duration-300">
                <CardContent className="p-6">
                  <div className="flex flex-col md:flex-row justify-between md:items-center gap-4">
                    <div className="space-y-4">
                      <div className="flex items-center gap-2">
                        <h3 className="text-xl font-semibold text-primary">
                          {request.shift.name}
                        </h3>
                        <Badge variant={request.is_filled ? "secondary" : "outline"}>
                          {request.is_filled ? "Filled" : "Open"}
                        </Badge>
                      </div>
                      <div className="space-y-2">
                        <p className="text-sm text-muted-foreground flex items-center">
                          <Clock className="mr-2 h-4 w-4 text-primary" />
                          {format(parseISO(`2000-01-01T${request.shift.start_time}`), 'h:mm a')} - 
                          {format(parseISO(`2000-01-01T${request.shift.end_time}`), 'h:mm a')}
                        </p>
                      </div>
                    </div>
                    {(request.is_eligible && !request.is_filled) ? (
                      <Button
                        className="w-full md:w-auto bg-primary text-primary-foreground hover:bg-primary/90 shadow-lg hover:shadow-xl transition-all duration-300"
                        onClick={() => onAccept(request.id)}
                      >
                        <CheckCircle className="mr-2 h-4 w-4" />
                        Accept Request
                      </Button>
                    ) : request.is_you?(<Button variant="success"> <CheckCircle /> Accepted</Button>):(
                      <Button variant="outline" className="w-full md:w-auto" disabled>
                        <XCircle className="mr-2 h-4 w-4" />
                        Not Eligible
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          ))
        )}
      </div>
    </ScrollArea>
  )
}

