

import { useState, useEffect } from "react"
import { fetchData } from "@/hooks/FetchData"
import { useToast } from "@/hooks/use-toast"
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Package2, ShoppingCart, AlertTriangle } from "lucide-react"

export function OrderPredictionDashboard() {
  const [predictions, setPredictions] = useState([])
  const [inputDays, setInputDays] = useState("7")
  const [loading, setLoading] = useState(false)
  const { toast } = useToast()
  const branch = JSON.parse(localStorage.getItem("data") || "{}").branch || 2
  const token = JSON.parse(localStorage.getItem("jwt"))

  const fetchPredictions = async () => {
    setLoading(true)
    try {
      const data = await fetchData(`order/prediction/order/?days=${inputDays}&branch=${branch}`, token, "GET")
      setPredictions(data)
      toast({
        title: "Success",
        description: "Order predictions fetched successfully",
      })
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to fetch order predictions",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchPredictions()
  }, [branch, token]) // Added dependencies for inputDays, branch, and token

  return (
    <div className="container mx-auto p-4 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold">Order Prediction Dashboard</h1>
        <div className="flex items-center">
          <div className="flex gap-2 mr-16">
            <p className="my-auto text-nowrap" >Predict for</p>
            <Input
              id="days"
              type="number"
              value={inputDays}
              onChange={(e) => setInputDays(e.target.value)}
              className="w-14"
            />
            <p className="my-auto" >days</p>
          </div>
          <Button onClick={fetchPredictions} disabled={loading}>
            {loading ? "Loading..." : "Predict"}
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {predictions.map((item) => (
          <Card key={item.raw_material.id} className="flex flex-col">
            <CardHeader>
              <CardTitle className="flex justify-between items-center">
                <span>{item.raw_material.name}</span>
                {item.required_boxes > item.predicted_boxes && <AlertTriangle className="h-5 w-5 text-yellow-500" />}
              </CardTitle>
              <CardDescription>
                Current stock: {item.raw_material.quantity} {item.raw_material.quantity_metric}
              </CardDescription>
            </CardHeader>
            <CardContent className="flex-grow">
              <div className="space-y-2">
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">Predicted boxes:</span>
                  <span className="font-semibold">{item.predicted_boxes}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">Required boxes:</span>
                  <span className="font-semibold">{item.required_boxes}</span>
                </div>
                {item.raw_material.usage && (
                  <div className="flex justify-between items-center">
                    <span className="text-sm text-muted-foreground">Usage per unit:</span>
                    <span className="font-semibold">
                      {item.raw_material.usage} {item.raw_material.usage_metric}
                    </span>
                  </div>
                )}
              </div>
            </CardContent>
            {/* <CardFooter className="bg-muted/50 rounded-b-lg">
              <div className="w-full flex justify-between items-center">
                <div className="flex items-center space-x-2">
                  <Package2 className="h-5 w-5 text-primary" />
                  <span className="text-sm font-medium">
                    {Math.max(0, item.required_boxes - item.predicted_boxes)} boxes needed
                  </span>
                </div>
                <Button variant="outline" size="sm">
                  <ShoppingCart className="h-4 w-4 mr-2" />
                  Order
                </Button>
              </div>
            </CardFooter> */}
          </Card>
        ))}
      </div>

      {predictions.length === 0 && !loading && (
        <Card>
          <CardContent className="flex justify-center items-center h-32">
            <p className="text-muted-foreground">No prediction data available. Try fetching predictions.</p>
          </CardContent>
        </Card>
      )}

      {loading && (
        <Card>
          <CardContent className="flex justify-center items-center h-32">
            <div className="w-8 h-8 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

