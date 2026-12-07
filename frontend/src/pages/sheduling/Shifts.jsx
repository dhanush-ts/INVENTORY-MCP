;

import React, { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { useForm } from "react-hook-form";
import { format, parse } from "date-fns";
import { Trash2, Plus, Loader2, Calendar, Clock, Info, Edit2, Save, X } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/hooks/use-toast";
import { cn } from "@/lib/utils";
import { fetchData } from "@/hooks/FetchData";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

// Generate timeline marks for a full 24-hour period
const timeMarks = Array.from({ length: 25 }, (_, i) => ({
  position: (i / 27) * 100,
  label: format(new Date().setHours(i, 0), "HH:mm"),
}));

// Calculate position for a given time on a 24-hour timeline
const calculatePosition = (timeString) => {
  const [hours, minutes] = timeString.split(":").map(Number);
  const totalMinutes = hours * 60 + minutes;
  return (totalMinutes / (24 * 60)) * 100;
};

// Calculate width for a time range on a 24-hour timeline
const calculateWidth = (startTime, endTime) => {
  const [startHours, startMinutes] = startTime.split(":").map(Number);
  const [endHours, endMinutes] = endTime.split(":").map(Number);
  const startTotalMinutes = startHours * 60 + startMinutes;
  const endTotalMinutes = endHours * 60 + endMinutes;
  return ((endTotalMinutes - startTotalMinutes) / (24 * 60)) * 100;
};

// Format time for display (e.g., "14:00:00" -> "14:00")
const formatTimeDisplay = (timeString) => {
  if (!timeString) return "N/A";
  try {
    return format(parse(timeString, "HH:mm:ss", new Date()), "HH:mm");
  } catch (error) {
    console.error("Error parsing time:", timeString, error);
    return "Invalid Time";
  }
};

// Determine shift color based on its name
const getShiftColor = (name) => {
  const colors = {
    Mrng: "bg-yellow-100 hover:bg-yellow-200 dark:bg-yellow-900/50 dark:hover:bg-yellow-900/70",
    Morning: "bg-yellow-100 hover:bg-yellow-200 dark:bg-yellow-900/50 dark:hover:bg-yellow-900/70",
    Noon: "bg-green-100 hover:bg-green-200 dark:bg-green-900/50 dark:hover:bg-green-900/70",
    Evening: "bg-blue-100 hover:bg-blue-200 dark:bg-blue-900/50 dark:hover:bg-blue-900/70",
    Night: "bg-purple-100 hover:bg-purple-200 dark:bg-purple-900/50 dark:hover:bg-purple-900/70",
    eve: "bg-blue-100 hover:bg-blue-200 dark:bg-blue-900/50 dark:hover:bg-blue-900/70",
  };

  const matchedColor = Object.entries(colors).find(([key]) =>
    name.toLowerCase().includes(key.toLowerCase())
  );

  return matchedColor
    ? matchedColor[1]
    : "bg-gray-100 hover:bg-gray-200 dark:bg-gray-700/50 dark:hover:bg-gray-700/70";
};

export const Shifts = () => {
  const token = JSON.parse(localStorage.getItem("jwt") || "{}");
  const branch = localStorage.getItem("branch");
  const [shifts, setShifts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [addingShift, setAddingShift] = useState(null);
  const [selectedShift, setSelectedShift] = useState(null);
  const [employeeRequirements, setEmployeeRequirements] = useState([]);
  const { toast } = useToast();
  const { register, handleSubmit, reset } = useForm();
  const [isMobile, setIsMobile] = useState(false);
  const [editingRequirement, setEditingRequirement] = useState(null);

  useEffect(() => {
    fetchShifts();
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  const checkMobile = () => {
    setIsMobile(window.innerWidth <= 768);
  };

  const fetchShifts = async () => {
    try {
      const data = await fetchData(`restaurant/shift/?branch=${branch}`, token, 'GET');
      setShifts(data);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch shifts",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleEditRequirement = (req) => {
    setEditingRequirement(req);
  };
  
  const handleSaveRequirement = async (req,count) => {
    try {
      await updateEmployeeRequirement(req.id, count);
      setEditingRequirement(null);
    } catch (error) {
      console.error("Failed to save requirement:", error);
    }
  };
  
  const handleCancelEdit = (req) => {
    setEditingRequirement(null);
    const updatedRequirements = employeeRequirements.map(r => 
      r.id === req.id ? { ...r, tempCount: r.count } : r
    );
    setEmployeeRequirements(updatedRequirements);
  };

  const handleAddShift = async (data) => {
    if (!addingShift) return;
    
    // Validate start and end time
    if (data.start_time >= data.end_time) {
      toast({
        title: "Error",
        description: "Start time must be earlier than end time",
        variant: "destructive",
      });
      return;
    }
  
    setLoading(true);
    try {
      const response = await fetchData(`restaurant/shift/?branch=${branch}`, token, 'POST', {
        name: data.name,
        start_time: data.start_time + ":00",
        end_time: data.end_time + ":00",
        day: addingShift,
      });
  
      toast({
        title: "Success",
        description: "Shift added successfully",
      });
      
      fetchShifts();
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to add shift",
        variant: "destructive",
      });
    } finally {
      setAddingShift(null);
      reset();
      setLoading(false);
    }
  };
  

  const handleDeleteShift = async () => {
    if (!selectedShift) return;
    setLoading(true);
    try {
      const response = await fetchData(`restaurant/shift/${selectedShift.id}/?branch=${branch}`, token, 'DELETE');
      await fetchShifts();
      toast({
        title: "Success",
        description: "Shift deleted successfully",
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete shift",
        variant: "destructive",
      });
    } finally {
      setSelectedShift(null);
      setLoading(false);
    }
  };

  const fetchEmployeeRequirements = async (slotId) => {
    try {
      const data = await fetchData(`restaurant/emp-requirement/${slotId}/`, token, 'GET');
      setEmployeeRequirements(data);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch employee requirements",
        variant: "destructive",
      });
    }
  };

  const updateEmployeeRequirement = async (id, count) => {
    try {
      await fetchData(`restaurant/emp-requirement/${id}/`, token, 'PATCH', { count });
      fetchEmployeeRequirements(selectedShift.id);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to update employee requirement",
        variant: "destructive",
      });
    }
  };

  if (isMobile) {
    return (
      <div className="p-4 text-center">
        <h2 className="text-xl font-bold mb-4">Feature Not Available</h2>
        <p>This feature is not available on mobile devices. Please use a desktop or tablet to access the full functionality.</p>
      </div>
    );
  }

  return (
    <div className="p-4 md:p-6 min-h-screen">
      <div className="max-w-[1800px] mx-auto">
        <div className="flex items-center gap-3 mb-8">
          <Calendar className="h-8 w-8 text-blue-600 dark:text-blue-400" />
          <h1 className="text-3xl md:text-4xl font-bold text-gray-900 dark:text-white">
            Everyday Shifts
          </h1>
        </div>

        {loading ? (
          <div className="flex justify-center items-center h-64">
            <Loader2 className="h-12 w-12 animate-spin text-blue-600 dark:text-blue-400" />
          </div>
        ) : (
          <div className="bg-white dark:bg-gray-800 rounded-xl border shadow-xl overflow-hidden">
            <div className="overflow-x-auto">
              <div className="min-w-[1800px] relative">
                {/* Timeline */}
                <div className="h-12 border-b border-gray-200 dark:border-gray-700 pl-[200px] relative">
                  {timeMarks.map(({ position, label }) => (
                    <div
                      key={position.toString()}
                      className="absolute top-0 bottom-0"
                      style={{ left: `calc(${position}% + 200px)` }}
                    >
                      <div className="h-full w-px bg-gray-200 dark:bg-gray-700" />
                      <span className="absolute -left-4 top-2 text-xs font-medium text-gray-500 dark:text-gray-400">
                        {label}
                      </span>
                    </div>
                  ))}
                </div>

                {/* Schedule Grid */}
                <div className="relative">
                  {days.map((day) => (
                    <div
                      key={day}
                      className="group flex border-b border-gray-200 dark:border-gray-700 relative h-24"
                      onClick={(e) => {
                        if (e.target === e.currentTarget) {
                          setAddingShift(day);
                        }
                      }}
                    >
                      <div 
                      onClick={(e) => {
                        if (e.target === e.currentTarget) {
                          setAddingShift(day);
                        }}}
                       className="w-[200px] border-r shrink-0 px-4 py-4 font-semibold text-gray-900 dark:text-white flex items-center">
                        {day}
                      </div>
                      <div className="flex-1 relative">
                        <div
                          onClick={(e) => {
                            if (e.target === e.currentTarget) {
                              setAddingShift(day);
                            }
                          }}
                          className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200 bg-blue-50/30 dark:bg-gray-700/30 flex items-center justify-center"
                        >
                          <Plus className="h-5 w-5 text-blue-600/50 dark:text-blue-400/50" />
                        </div>
                        {shifts
                          .filter((shift) => shift.day === day)
                          .map((shift) => (
                            <motion.button
                              key={shift.id}
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedShift(shift);
                                fetchEmployeeRequirements(shift.id);
                              }}
                              style={{
                                left: `${calculatePosition(shift.start_time)}%`,
                                width: `${calculateWidth(shift.start_time, shift.end_time)}%`,
                              }}
                              className={cn(
                                "absolute top-2 bottom-2 rounded-lg px-3 py-2 shadow-md text-sm font-medium focus:outline-none",
                                getShiftColor(shift.name)
                              )}
                            >
                              <div className="truncate">{shift.name}</div>
                              <div className="text-xs text-gray-600 dark:text-gray-400">
                                {formatTimeDisplay(shift.start_time)} - {formatTimeDisplay(shift.end_time)}
                              </div>
                            </motion.button>
                          ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Dialogs for adding/deleting shifts */}
        <Dialog open={!!addingShift} onOpenChange={setAddingShift}>
          <DialogContent className="sm:max-w-[425px]">
            <DialogHeader>
              <DialogTitle className="text-2xl">Add Shift for {addingShift}</DialogTitle>
            </DialogHeader>
            <form onSubmit={handleSubmit(handleAddShift)} className="space-y-6">
              <div className="space-y-4">
                <div>
                  <Label htmlFor="name" className="text-sm font-medium">Shift Name</Label>
                  <Input id="name" {...register("name", { required: true })} className="mt-1" placeholder="Enter shift name" />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label htmlFor="start_time" className="text-sm font-medium">Start Time</Label>
                    <Input id="start_time" type="time" {...register("start_time", { required: true })} className="mt-1" />
                  </div>
                  <div>
                    <Label htmlFor="end_time" className="text-sm font-medium">End Time</Label>
                    <Input id="end_time" type="time" {...register("end_time", { required: true })} className="mt-1" />
                  </div>
                </div>
              </div>
              <DialogFooter>
                <Button type="submit" disabled={loading} className="w-full">
                  {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Plus className="h-4 w-4 mr-2" />}
                  Add Shift
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>

        <Dialog open={!!selectedShift} onOpenChange={() => setSelectedShift(null)}>
          <DialogContent className="sm:max-w-[600px]">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2 text-2xl">
                <Info className="h-6 w-6" />
                Shift Details and Employee Requirements
              </DialogTitle>
            </DialogHeader>
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label className="text-sm font-medium">Shift Name</Label>
                  <p className="mt-1 text-lg font-semibold">{selectedShift?.name}</p>
                </div>
                <div>
                  <Label className="text-sm font-medium">Day / Time</Label>
                  <p className="mt-1 text-lg font-semibold">
                    {selectedShift?.day} / {formatTimeDisplay(selectedShift?.start_time)} - {formatTimeDisplay(selectedShift?.end_time)}
                  </p>
                </div>
              </div>
              <div>
                <h3 className="text-lg font-semibold mb-2">Employee Requirements</h3>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>User Role</TableHead>
                      <TableHead className="text-center">No. People Required</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {employeeRequirements.map((req) => (
                      <TableRow key={req.id}>
                        <TableCell className="align-middle">{req.employee_type}</TableCell>
                        <TableCell className="align-middle text-center">
                          <div className="inline-flex items-center space-x-12"> {/* Adjust spacing */}
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => handleSaveRequirement(req, req.count - 1)}
                              disabled={req.count === 0}
                              className="h-8 w-8 flex items-center justify-center"
                            >
                              -
                            </Button>
                            <span className="text-lg font-semibold">{req.count}</span>
                            <Button
                              size="sm"
                              onClick={() => handleSaveRequirement(req, req.count + 1)}
                              className="h-8 w-8 flex items-center justify-center"
                            >
                              +
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>
            <DialogFooter className="space-x-2">
              <Button variant="outline" onClick={() => setSelectedShift(null)}>
                Close
              </Button>
              <Button
                variant="destructive"
                onClick={handleDeleteShift}
                disabled={loading}
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Trash2 className="h-4 w-4 mr-2" />}
                Delete Shift
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </div>
  );
};

export default Shifts;

