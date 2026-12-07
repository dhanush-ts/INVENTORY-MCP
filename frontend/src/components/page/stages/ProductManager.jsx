"use client"

import { useState, useEffect } from "react"
import { DragDropContext } from "react-beautiful-dnd"
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { ProductCard } from "./ProductCard"
import { ProductDetailsPopup } from "./ProductDetails"
import { useToast } from "@/hooks/use-toast"
import { StrictModeDroppable } from "./Dropable"
import { api } from "@/api"
import { format } from "date-fns"
import { Input } from "@/components/ui/input"
import {
  Package,
  Receipt,
  Refrigerator,
  Search,
  ShieldAlert,
  ThermometerSnowflake,
  TriangleAlert,
  UtensilsCrossed,
} from "lucide-react"

const ProductManagement = () => {
  const { toast } = useToast()
  const [items, setItems] = useState([])
  const [filteredItems, setFilteredItems] = useState([]) // State for filtered items
  const [searchQuery, setSearchQuery] = useState("") // State for search query
  const [stages, setStages] = useState([])
  const [conditions, setConditions] = useState([])
  const [selectedProduct, setSelectedProduct] = useState(null)
  const branch = JSON.parse(localStorage.getItem("branch"))
  const jwt = JSON.parse(localStorage.getItem("jwt"))

  useEffect(() => {
    const data = JSON.parse(localStorage.getItem("data") || "{}")
    setStages(data.stages || [])
    setConditions(data.conditions || [])
    fetchProducts()
  }, [])

  useEffect(() => {
    const filtered = items.filter((item) => item.raw_material.name.toLowerCase().includes(searchQuery.toLowerCase()))
    setFilteredItems(filtered)
  }, [searchQuery, items])

  const fetchProducts = async () => {
    try {
      const response = await fetch(`${api}inventory/stock-list/?branch=${branch}`, {
        headers: {
          Authorization: `Bearer ${jwt}`,
        },
      })
      if (!response.ok) throw new Error("Failed to fetch products")
      const products = await response.json()
      setItems(products)
      setFilteredItems(products)
    } catch (error) {
      console.error("Error fetching products:", error)
      toast({
        title: "Error",
        description: "Failed to fetch products. Please try again.",
        variant: "destructive",
      })
    }
  }

  const onDragEnd = async (result) => {
    const { destination, source, draggableId } = result

    if (!destination) return

    if (destination.droppableId === source.droppableId && destination.index === source.index) {
      return
    }

    const newStage = stages.find((s) => s.id === Number.parseInt(destination.droppableId))?.stage
    await updateItemStage(draggableId, newStage)
  }

  const updateItemStage = async (itemId, newStage) => {
    try {
      const item = items.find((i) => i.id === itemId)

      if (!item) {
        console.error(`Item with id ${itemId} not found.`)
        return
      }

      const stage = stages.find((stage) => stage.stage === newStage)

      const payload = {
        stage: stage.id,
        product: item.raw_material.id,
        expiry_at: format(new Date(item.expiry_at), "yyyy-MM-dd HH:mm:ss"),
        condition: item.condition,
        cost: item.cost,
        available_percent: item.available_percent,
      }

      const response = await fetch(`${api}inventory/qrcode/${itemId}/`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${jwt}`,
        },
        body: JSON.stringify(payload),
      })

      if (!response.ok) {
        // show the API's own reason, e.g. the FIFO rule "Select an older stock first"
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || `Couldn't move the item (status ${response.status})`)
      }

      const responseData = await response.json()

      setItems((prevItems) => prevItems.map((item) => (item.id === itemId ? { ...item, stage: newStage } : item)))

      toast({
        title: "Item Updated",
        description: `Item successfully moved to the "${newStage}" stage.`,
        variant: "success",
        duration: 3000,
      })
    } catch (error) {
      console.error("Error updating item stage:", error)

      toast({
        title: "Move blocked",
        description: error.message,
        variant: "destructive",
      })
    }
  }

  const handleProductUpdate = async (updatedProduct) => {
    try {
      const stage = stages.find((stage) => stage.stage === updatedProduct.stage)
      const response = await fetch(`${api}inventory/qrcode/${updatedProduct.id}/`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${jwt}`,
        },
        body: JSON.stringify({
          stage: stage.id,
          product: updatedProduct.raw_material.id,
          expiry_at: format(new Date(updatedProduct.expiry_at), "yyyy-MM-dd HH:mm:ss"),
          condition: updatedProduct.condition,
          cost: updatedProduct.cost,
          available_percent: updatedProduct.available_percent,
        }),
      })

      if (!response.ok) throw new Error("Failed to update product")

      setItems((prevItems) => prevItems.map((item) => (item.id === updatedProduct.id ? updatedProduct : item)))
      setSelectedProduct(null)
      toast({
        title: "Product Updated",
        description: "Product details have been successfully updated.",
        variant: "success",
        duration: 3000,
      })
    } catch (error) {
      console.error("Error updating product:", error)
      toast({
        title: "Error",
        description: "Failed to update product. Please try again.",
        variant: "destructive",
      })
    }
  }

  function getIcon(stage) {
    try {
      const icons = {
        Fridge: () => <Refrigerator />,
        Freezer: () => <ThermometerSnowflake />,
        Kitchen: () => <UtensilsCrossed />,
      }
      return icons[stage]()
    } catch (e) {
      console.error("Error getting icon:", e)
      return <ShieldAlert />
    }
  }

  let no = stages.length
  if (no % 2 == 1) {
    no = Math.min(3, stages.length)
  } else {
    no = Math.min(2, stages.length)
  }

  return (
    <>
      <div className="container mx-auto p-4">
        <div className="flex justify-between">
          <h1 className="text-2xl font-bold mb-4 text-center">Product Management</h1>
          <div className="relative max-w-full">
            <Search className="absolute left-3 z-10 top-1/3 transform -translate-y-1/2 text-gray-400 h-5 w-5" />
            <Input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search products..."
              className="pl-10 w-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-md focus:ring-2 focus:ring-blue-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <Receipt className="h-5 w-5 text-gray-500" /> {/* Icon added here */}
                Total Inventory Cost
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                $ {filteredItems.reduce((total, item) => total + item.cost, 0).toLocaleString()}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <Package className="h-5 w-5 text-gray-500" />
                Total Items
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{filteredItems.length}</div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <TriangleAlert className="h-5 w-5 text-gray-500" />
                Low Stock Items
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {filteredItems.filter((item) => Number.parseFloat(item.available_percent) < 25).length}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <ShieldAlert className="h-5 w-5 text-gray-500" />
                Expired Items
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {filteredItems.filter((item) => item.condition==="Expired").length}
              </div>
            </CardContent>
          </Card>
        </div>

        <DragDropContext onDragEnd={onDragEnd}>
          <div className={`grid mt-4 grid-cols-${no} gap-4`}>
            {stages.map((stage) => {
              const stageItems = filteredItems.filter((item) => item.stage === stage.stage)

              return (
                <Card key={stage.id} className="bg-gray-50 dark:bg-primary/20">
                  <CardHeader className="p-4">
                    {/* <CardIcon className="text-2xl text-primary" icon={getIcon(stage.stage)} /> */}
                    <p className="m-auto bg-blue-100 p-2 rounded-lg text-blue-700">{getIcon(stage.stage)}</p>
                    <CardTitle className="capitalize text-lg text-center">{stage.stage}</CardTitle>
                  </CardHeader>
                  <StrictModeDroppable droppableId={stage.id.toString()}>
                    {(provided) => (
                      <CardContent
                        {...provided.droppableProps}
                        ref={provided.innerRef}
                        className="p-2 min-h-[200px] max-h-[calc(100vh-200px)] overflow-y-auto"
                      >
                        <div className="grid grid-cols-2 md:grid-cols-1 lg:grid-cols-2 gap-2">
                          {stageItems.map((item, index) => (
                            <ProductCard
                              key={item.id}
                              item={item}
                              index={index}
                              onClick={() => setSelectedProduct(item)}
                            />
                          ))}
                        </div>
                        {provided.placeholder}
                      </CardContent>
                    )}
                  </StrictModeDroppable>
                </Card>
              )
            })}
          </div>
        </DragDropContext>

        {selectedProduct && (
          <ProductDetailsPopup
            product={selectedProduct}
            onClose={() => setSelectedProduct(null)}
            onUpdate={handleProductUpdate}
            stages={stages}
            conditions={conditions}
          />
        )}
      </div>
    </>
  )
}

export default ProductManagement

