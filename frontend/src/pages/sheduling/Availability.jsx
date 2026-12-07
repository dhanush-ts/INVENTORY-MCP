

import React, { useState, useEffect } from 'react'
import { fetchData } from '@/hooks/FetchData'
import { useToast } from '@/hooks/use-toast'
import { format, parse } from 'date-fns'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Trash2, Clock, Calendar, Loader2 } from 'lucide-react'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"

const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export const Availability = () => {
  const [availability, setAvailability] = useState([])
  const [loading, setLoading] = useState(true)
  const [addSlotDay, setAddSlotDay] = useState(null)
  const [deleteSlotId, setDeleteSlotId] = useState(null)
  const [newSlot, setNewSlot] = useState({ start_time: '09:00', end_time: '17:00' })
  const { toast } = useToast()

  useEffect(() => {
    fetchAvailability()
  }, [])

  const fetchAvailability = async () => {
    try {
      const token = JSON.parse(localStorage.getItem('jwt'))
      const data = await fetchData('user/availability/', token, 'GET')
      setAvailability(data)
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to fetch availability data.',
        variant: 'destructive',
      })
    } finally {
      setLoading(false)
    }
  }

  const handleAddSlot = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const token = JSON.parse(localStorage.getItem('jwt'))
      await fetchData('user/availability/', token, 'POST', {
        day: addSlotDay,
        start_time: newSlot.start_time + ':00',
        end_time: newSlot.end_time + ':00',
      })
      toast({
        variant: 'success',
        title: 'Success',
        description: 'New availability slot added.',
      })
      setAddSlotDay(null)
      await fetchAvailability()
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to add new availability slot.',
        variant: 'destructive',
      })
    } finally {
      setLoading(false)
    }
  }

  const handleDeleteSlot = async () => {
    setLoading(true)
    try {
      const token = JSON.parse(localStorage.getItem('jwt'))
      await fetchData(`user/availability/${deleteSlotId}/`, token, 'DELETE')
      toast({
        title: 'Success',
        variant: 'success',
        description: 'Availability slot deleted.',
      })
      setDeleteSlotId(null)
      await fetchAvailability()
    } catch (error) {
      toast({
        title: 'Error',
        description: 'Failed to delete availability slot.',
        variant: 'destructive',
      })
    } finally {
      setLoading(false)
    }
  }

  const formatTime = (time) => {
    return format(parse(time, 'HH:mm:ss', new Date()), 'h:mm a')
  }

  return (
    <div className="min-h-screen font-sans text-gray-900 dark:text-gray-100 transition-colors duration-300">
      <div className="container mx-auto px-4 py-12">
        <h1 className="text-4xl font-extrabold  mb-12 bg-clip-text text-transparent bg-primary dark:bg-primary">
          Weekly Availability
        </h1>

        {loading ? (
          <div className="flex justify-center items-center h-64">
            <Loader2 className="h-16 w-16 animate-spin text-primary dark:text-primary" />
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4 gap-6">
            {days.map((day) => (
              <motion.div
                key={day}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3 }}
                className="border dark:bg-gray-800 rounded-xl p-6 shadow-lg hover:shadow-xl transition-shadow duration-300"
              >
                <h2 className="text-xl font-semibold mb-4 flex items-center text-primary dark:text-primary">
                  <Calendar className="mr-2 h-6 w-6" />
                  {day}
                </h2>
                <div className="space-y-3">
                  <AnimatePresence>
                    {availability
                      .filter((slot) => slot.day === day)
                      .map((slot) => (
                        <motion.div
                          key={slot.id}
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: 'auto' }}
                          exit={{ opacity: 0, height: 0 }}
                          transition={{ duration: 0.2 }}
                          className="bg-primary-50 dark:bg-primary-700 rounded-lg p-3 flex justify-between items-center"
                        >
                          <span className="flex items-center text-sm font-medium text-gray-700 dark:text-gray-300">
                            <Clock className="mr-2 h-4 w-4 text-primary-500 dark:text-indigo-400" />
                            {formatTime(slot.start_time)} - {formatTime(slot.end_time)}
                          </span>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => setDeleteSlotId(slot.id)}
                            className="text-red-500 hover:text-red-700 hover:bg-red-100 dark:hover:bg-red-900 rounded-full"
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </motion.div>
                      ))}
                  </AnimatePresence>
                  <Button
                    variant="outline"
                    size="sm"
                    className="w-full mt-2 bg-primary-100 text-primary-700 hover:bg-primary-200 dark:bg-indigo-900 dark:text-primary-300 dark:hover:bg-primary-800 transition-colors duration-300"
                    onClick={() => setAddSlotDay(day)}
                  >
                    <Plus className="mr-2 h-4 w-4" /> Add Slot
                  </Button>
                </div>
              </motion.div>
            ))}
          </div>
        )}

        <Dialog open={addSlotDay !== null} onOpenChange={() => setAddSlotDay(null)}>
          <DialogContent className="bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100">
          <DialogDescription></DialogDescription>
            <DialogHeader>
              <DialogTitle className="text-2xl font-semibold text-indigo-700 dark:text-indigo-400">
                Add Availability for {addSlotDay}
              </DialogTitle>
            </DialogHeader>
            <form onSubmit={handleAddSlot} className="space-y-6">
              <div className="grid grid-cols-2 gap-6">
                <div className="space-y-2">
                  <Label htmlFor="start_time" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Start Time
                  </Label>
                  <Input
                    id="start_time"
                    type="time"
                    value={newSlot.start_time}
                    onChange={(e) => setNewSlot({ ...newSlot, start_time: e.target.value })}
                    required
                    className="bg-gray-50 dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-900 dark:text-gray-100"
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="end_time" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    End Time
                  </Label>
                  <Input
                    id="end_time"
                    type="time"
                    value={newSlot.end_time}
                    onChange={(e) => setNewSlot({ ...newSlot, end_time: e.target.value })}
                    required
                    className="bg-gray-50 dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-900 dark:text-gray-100"
                  />
                </div>
              </div>
              <DialogFooter>
                <Button type="submit" disabled={loading} className="bg-primary-600 hover:bg-primary-700 text-white">
                  {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}
                  Add Slot
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>

        <Dialog open={deleteSlotId !== null} onOpenChange={() => setDeleteSlotId(null)}>
          <DialogContent className="bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100">
          <DialogDescription></DialogDescription>
            <DialogHeader>
              <DialogTitle className="text-2xl font-semibold text-red-600 dark:text-red-400">
                Confirm Deletion
              </DialogTitle>
            </DialogHeader>
            <p className="text-primary-700 dark:text-gray-300">Are you sure you want to delete this availability slot?</p>
            <DialogFooter>
              <Button variant="outline" onClick={() => setDeleteSlotId(null)} className="text-gray-700 dark:text-gray-300">
                Cancel
              </Button>
              <Button variant="destructive" onClick={handleDeleteSlot} disabled={loading} className="bg-red-600 hover:bg-red-700 text-white">
                {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}
                Delete
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </div>
  )
}

