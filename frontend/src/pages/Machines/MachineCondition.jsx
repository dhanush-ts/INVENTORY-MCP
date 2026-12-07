import React, { useState, useEffect } from "react"
import { MachineCard } from "@/components/page/machines/MachineCard"
import { DateChange } from "@/components/page/scheduling/DateChange"
import { fetchData } from "@/hooks/FetchData"
import { addDays, subDays, format } from "date-fns"
import { Skeleton } from "@/components/ui/skeleton"
import { useToast } from "@/hooks/use-toast"
import { motion } from "framer-motion"
import { Button } from "@/components/ui/button"
import { AbnormalRecordsDialog } from "./AbnormalRecordsTable" 

export const MachineCondition = () => {
  const [date, setDate] = useState(new Date())
  const [data, setData] = useState([])
  const [abnormalData, setAbnormalData] = useState([])
  const [loading, setLoading] = useState(true)
  const [abnormalLoading, setAbnormalLoading] = useState(false)
  const [error, setError] = useState(null)
  const [showAbnormalDialog, setShowAbnormalDialog] = useState(false)
  const { toast } = useToast()

  const getTemperatureColor = (value, lower, upper, normal) => {
    if (value < lower) return "text-blue-500"
    if (value > upper) return "text-red-500"
    if (value === normal) return "text-green-500"
    return "text-yellow-500"
  }

  const handleDateChange = (amount) => {
    setDate((prevDate) => (amount > 0 ? addDays(prevDate, amount) : subDays(prevDate, Math.abs(amount))))
  }

  const fetchAbnormalRecords = async () => {
    setAbnormalLoading(true)
    try {
      const response = await fetchData(
        `restaurant/machine-condition/overall/abnormal/?branch=${JSON.parse(localStorage.getItem("branch"))}`,
        JSON.parse(localStorage.getItem("jwt")),
      )
      setAbnormalData(response)
      setShowAbnormalDialog(true)
    } catch (e) {
      toast({
        title: "Error",
        description: "Failed to fetch abnormal records. Please try again.",
        variant: "destructive",
      })
    } finally {
      setAbnormalLoading(false)
    }
  }

  useEffect(() => {
    const fetchMachineData = async () => {
      setLoading(true)
      setError(null)
      try {
        const response = await fetchData(
          `restaurant/machine-condition/overall/${date.toISOString().split("T")[0]}/?branch=${JSON.parse(localStorage.getItem("branch"))}`,
          JSON.parse(localStorage.getItem("jwt")),
        )
        setData(response)
      } catch (e) {
        setError(e.message)
        toast({
          title: "Error",
          description: "Failed to fetch machine data. Please try again.",
          variant: "destructive",
        })
      } finally {
        setLoading(false)
      }
    }
    fetchMachineData()
  }, [date, toast])

  return (
    <div className="py-8 px-4 sm:px-6 lg:px-8">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-8">
        <h1 className="text-4xl font-bold mb-4 sm:mb-0">Machine Condition</h1>
          <DateChange currentDate={date} handleDateChange={handleDateChange} />
          <Button onClick={fetchAbnormalRecords} disabled={abnormalLoading}>
            {abnormalLoading ? "Loading..." : "Abnormal records"}
          </Button>
      </div>
      <AbnormalRecordsDialog
        open={showAbnormalDialog}
        onOpenChange={setShowAbnormalDialog}
        data={abnormalData}
      />
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[...Array(6)].map((_, index) => (
            <Skeleton key={index} className="h-64 w-full" />
          ))}
        </div>
      ) : error ? (
        <p className="text-center text-red-500">Error: {error}</p>
      ) : (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5 }}
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6"
        >
          {data.map((machine) => (
            <motion.div
              key={machine.id}
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ duration: 0.3 }}
            >
              <MachineCard getTemperatureColor={getTemperatureColor} all={false} machine={machine} />
            </motion.div>
          ))}
        </motion.div>
      )}
    </div>
  )
}

export default MachineCondition
