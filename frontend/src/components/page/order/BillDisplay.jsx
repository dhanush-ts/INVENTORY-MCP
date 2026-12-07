"use client"

import { useState, useEffect, useCallback } from "react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"
import { Separator } from "@/components/ui/separator"
import { cn } from "@/lib/utils"
import { Toast } from "@/components/ui/toast"
import { api } from "@/api"
import { Button } from "@/components/ui/button"
import { Calendar } from 'lucide-react'
import { format, addDays, isToday } from 'date-fns'
import { DateChange } from '@/components/page/scheduling/DateChange'


const BillDisplay = () => {
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [currentDate, setCurrentDate] = useState(new Date())

  const branch = JSON.parse(localStorage.getItem("branch") || "2")
  const token = JSON.parse(localStorage.getItem("jwt") || "")
  const todayDate = format(currentDate, 'yyyy-MM-dd')

  const fetchBills = useCallback(async () => {
    setLoading(true)
    setError(null)

    try {
      const response = await fetch(`${api}order/history/${todayDate}/?branch=${branch}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })

      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`)
      }

      const data = await response.json()
      setOrders(data)
    } catch (error) {
      console.error("Error fetching orders:", error)
      setError("Failed to load orders. Please try again.")
      Toast({
        title: "Error",
        description: "Failed to load orders",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }, [branch, token, todayDate])

  useEffect(() => {
    fetchBills(format(currentDate, 'yyyy-MM-dd'))
  }, [currentDate])

  const handleDateChange = (amount) => {
    setCurrentDate(prevDate => addDays(prevDate, amount))
  }

  if (loading) return <div>Loading...</div>
  if (error) return <div className="text-red-500">{error}</div>

  return (
    <div className="min-h-screen">
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div className="mb-8">
          <div className="flex flex-col md:flex-row justify-between items-center gap-4">
            <h1 className="text-3xl font-bold text-foreground">Invoices</h1>
   
          </div>
        
          <DateChange handleDateChange={handleDateChange} currentDate={currentDate} />
        </div>

        <div className="grid grid-cols-3 gap-6 overflow-x-auto">
          {orders.length === 0 ? (
            <div className="text-muted-foreground text-center col-span-3">
              No orders found for {format(currentDate, 'MMMM d, yyyy')}.
            </div>
          ) : (
            orders.map((order) => {
              const orderDate = new Date(order.ordered_at);

              return (
                <Card key={order.id} className="shadow-none border-1 w-[300px] flex-shrink-0">
                  <CardContent className="p-4 flex flex-col h-full">
                    <div className="flex justify-between items-center gap-2 mb-6">
                      <div>
                        <Badge
                          variant="destructive"
                          className="bg-red-50 text-red-400 hover:bg-red-50"
                        >
                          ID: {order.id}
                        </Badge>
                      </div>
                      <div>
                        <Badge variant="secondary" className="bg-green-50 text-green-700 hover:bg-green-50">
                          {orderDate.toLocaleDateString("en-US", {
                            day: "2-digit",
                            month: "short",
                            year: "numeric",
                          })}
                        </Badge>
                        <Badge variant="secondary" className="bg-purple-50 text-purple-700 hover:bg-purple-50">
                          {orderDate.toLocaleTimeString("en-US", {
                            hour: "2-digit",
                            minute: "2-digit",
                            hour12: false,
                          })}
                        </Badge>
                      </div>
                    </div>

                    <div className="flex-1 flex flex-col">
                      <div className="space-y-1">
                        {order.order_items.map((item) => (
                          <div
                            key={item.id}
                            className="flex justify-start items-center py-2 gap-4"
                          >
                            <div className="flex-1 text-left">
                              <span className="font-medium text-foreground">{item.menu_item}</span>
                            </div>
                            <div className="flex items-center gap-6">
                              <span className="text-muted-foreground">x{item.quantity}</span>
                              <span className="font-mono w-16 text-right text-foreground">
                                ${item.total_price.toFixed(2)}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                      <div className="mt-auto pt-2">
                        <Separator className="mb-4" />
                        <div className="flex justify-between items-center">
                          <span className="font-semibold text-foreground">Total</span>
                          <span className="font-mono font-semibold text-foreground">
                            ${order.total_cost.toFixed(2)}
                          </span>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })
          )}
        </div>
      </div>
    </div>
  )
}

export default BillDisplay