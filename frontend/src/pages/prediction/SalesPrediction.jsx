"use client"

import { useState, useEffect } from "react"
import { useToast } from "@/hooks/use-toast"
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts"
import { TrendingUp, TrendingDown, Cookie } from "lucide-react"
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart"
import { fetchData } from "@/hooks/FetchData"

export function SalesPredictionDashboard() {
  const [predictions, setPredictions] = useState([])
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [inputDays, setInputDays] = useState("7")
  const [predictionDays, setPredictionDays] = useState("7")
  const [loading, setLoading] = useState(false)
  const { toast } = useToast()
  const branch = JSON.parse(localStorage.getItem("data") || "{}").branch || 2
  const token = JSON.parse(localStorage.getItem("jwt"))
  const [isCustomDays, setIsCustomDays] = useState(false)

  useEffect(() => {
    console.log("Predictions:", predictions)
    console.log("Selected Product:", selectedProduct)
    if (predictions.length > 0 && !selectedProduct) {
      setSelectedProduct(predictions[0].menu_item)
    }
  }, [predictions, selectedProduct])

  useEffect(() => {
    fetchPredictions()
  }, [])

  const fetchPredictions = async () => {
    setLoading(true)
    try {
      console.log('predictionDays', predictionDays)
      const daysToFetch = inputDays 
      const data = await fetchData(`order/prediction/sales/?days=${daysToFetch}&branch=${branch}`, token, "GET")
      setPredictions(data)
      setPredictionDays(daysToFetch)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch sales predictions",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }

  const getTotalQuantity = (prediction) => {
    return prediction.reduce((sum, day) => sum + day.quantity, 0)
  }

  const getAllProductsTotalQuantity = () => {
    return predictions.reduce((sum, product) => sum + getTotalQuantity(product.prediction), 0)
  }

  const getChartData = () => {
    if (!selectedProduct) return []
    const productData = predictions.find((p) => p.menu_item.id === selectedProduct.id)
    const chartData = productData
      ? productData.prediction.map((day) => ({
          date: day.date,
          quantity: day.quantity,
        }))
      : []
    console.log("Chart Data:", chartData)
    return chartData
  }

  const getPercentageChange = () => {
    if (!selectedProduct || getChartData().length < 2) return 0
    const data = getChartData()
    const firstDay = data[0].quantity
    const lastDay = data[data.length - 1].quantity
    return (((lastDay - firstDay) / firstDay) * 100).toFixed(1)
  }

  const chartConfig = {
    quantity: {
      label: "Quantity",
      color: "hsl(var(--primary))",
    },
  }

  return (
    <div className="container mx-auto p-4 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold">Sales Prediction Dashboard</h1>
        <div className="flex max-w-lg justify-between">
            <p className="mx-2 text-nowrap my-auto">Predict for</p>
            <Select
            className="mx-2 my-auto"
              onValueChange={(value) => {
                if (value === "custom") {
                  setIsCustomDays(true)
                } else {
                  setIsCustomDays(false)
                  setInputDays(value)
                }
              }}
            >
              <SelectTrigger className="w-[180px]">
                <SelectValue placeholder="Select days" />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectItem value="3">3 Days</SelectItem>
                  <SelectItem value="7">7 days</SelectItem>
                  <SelectItem value="14">14 days</SelectItem>
                  <SelectItem value="30">30 days</SelectItem>
                  <SelectItem value="custom">Custom</SelectItem>
                </SelectGroup>
              </SelectContent>
            </Select>
            <div className="w-24"></div>
            <p className="text-nowrap mx-2 my-auto">Predict for</p>
            <Input
              id="days"
              type="number"
              value={inputDays}
              onChange={(e) => setInputDays(e.target.value)}
              className="w-14 mx-2 my-auto"
              disabled={!isCustomDays}
            />
            <span className="my-auto mx-2">days</span>
          <Button onClick={fetchPredictions} disabled={loading}>
            {loading ? "Loading..." : "Predict"}
          </Button>
        </div>
      </div>

      {predictions.length > 0 && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">Product</CardTitle>
              </CardHeader>
              <CardContent>
                <Select
                  value={selectedProduct?.id.toString()}
                  onValueChange={(value) =>
                    setSelectedProduct(predictions.find((p) => p.menu_item.id.toString() === value)?.menu_item || null)
                  }
                >
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Select a product" />
                  </SelectTrigger>
                  <SelectContent>
                    {predictions.map((prediction) => (
                      <SelectItem key={prediction.menu_item.id} value={prediction.menu_item.id.toString()}>
                        {prediction.menu_item.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">Total Quantity ({selectedProduct?.name})</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">
                  {selectedProduct
                    ? getTotalQuantity(predictions.find((p) => p.menu_item.id === selectedProduct.id)?.prediction || [])
                    : 0}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">Prediction Days</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{predictionDays}</div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">Total Quantity (All Products)</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{getAllProductsTotalQuantity()}</div>
              </CardContent>
            </Card>
          </div>

          <div className="flex gap-8">
            <Card className="w-2/3">
              <CardHeader>
                <CardTitle>Sales Prediction Chart</CardTitle>
                <CardDescription>
                  {selectedProduct ? `${selectedProduct.name} - ` : ""}
                  Next {predictionDays} days
                </CardDescription>
              </CardHeader>
              <CardContent>
                {getChartData().length === 0 ? (
                  <div className="flex justify-center items-center h-[400px]">
                    <p className="text-muted-foreground">No data available for the selected product.</p>
                  </div>
                ) : (
                  <ChartContainer config={chartConfig} className="w-full h-[400px]">
                    <LineChart data={getChartData()} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis
                        dataKey="date"
                        tickLine={false}
                        tickMargin={8}
                        tickFormatter={(value) => new Date(value).toLocaleDateString()}
                      />
                      <YAxis width={40} domain={["auto", "auto"]} />
                      <ChartTooltip
                        content={
                          <ChartTooltipContent
                            className="w-[200px]"
                            labelFormatter={(value) =>
                              new Date(value).toLocaleDateString("en-US", {
                                month: "short",
                                day: "numeric",
                                year: "numeric",
                              })
                            }
                          />
                        }
                      />
                      <Line
                        type="monotone"
                        dataKey="quantity"
                        stroke="hsl(var(--primary))"
                        strokeWidth={2}
                        dot={{ fill: "hsl(var(--primary))", r: 4 }}
                        activeDot={{ r: 8 }}
                      />
                    </LineChart>
                  </ChartContainer>
                )}
              </CardContent>
              <CardFooter className="flex-col items-start gap-2 text-sm">
                <div className="flex gap-2 font-medium leading-none">
                  {getPercentageChange() > 0 ? (
                    <>
                      Trending up by {getPercentageChange()}% <TrendingUp className="h-4 w-4 text-green-500" />
                    </>
                  ) : (
                    <>
                      Trending down by {Math.abs(getPercentageChange())}%{" "}
                      <TrendingDown className="h-4 w-4 text-red-500" />
                    </>
                  )}
                </div>
                <div className="leading-none text-muted-foreground">
                  Showing predicted sales for the next {predictionDays} days
                </div>
              </CardFooter>
            </Card>
            <Card className="w-1/3">
              <CardHeader>
                <CardTitle>Product Demand</CardTitle>
                <CardDescription>Each product demand for next {predictionDays} days</CardDescription>
              </CardHeader>
              <CardContent className="h-[380px] overflow-y-auto pr-2 scrollbar-thin scrollbar-thumb-rounded-md scrollbar-track-transparent scrollbar-thumb-muted-foreground/20 hover:scrollbar-thumb-muted-foreground/30">
                <div className="space-y-2">
                  {predictions.map((pred) => (
                    <Card key={pred.menu_item.id} className="flex items-center justify-between p-4">
                      <div className="flex gap-4">
                        <Cookie className="h-5 w-5" />
                        <p className="font-semibold">{pred.menu_item.name}</p>
                      </div>
                      <p className="font-semibold">{getTotalQuantity(pred.prediction)}</p>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

