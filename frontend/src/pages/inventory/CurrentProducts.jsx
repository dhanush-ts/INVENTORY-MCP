"use client"

import { useEffect, useState } from "react"
import { fetchData } from "@/hooks/FetchData"
import { useToast } from "@/hooks/use-toast"
import { PlusCircle, Loader2, Package, Scale, Hash, PackageOpen, Warehouse, X, Trash } from "lucide-react"
import { motion, AnimatePresence } from "framer-motion"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"

export const CurrentProducts = () => {
  const { toast } = useToast()
  const [products, setProducts] = useState([])
  const [loading, setLoading] = useState(true)
  const [showAddForm, setShowAddForm] = useState(false)
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [newProduct, setNewProduct] = useState({
    name: "",
    quantity: "",
    quantity_metric: "Kilogram",
    usage_metric: "Gram",
    usage: "",
  })
  const token = JSON.parse(localStorage.getItem("jwt"))
  const branch = JSON.parse(localStorage.getItem("branch")) || 2
  const add_data = JSON.parse(localStorage.getItem("data"))
  const perm = JSON.parse(localStorage.getItem("perm"))

  const loadProducts = async () => {
    try {
      setLoading(true)
      const data = await fetchData(`inventory/raw-material/?branch=${branch}`, token, "GET")
      setProducts(data)
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to load products. Please try again.",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }

  const handleDelete = async () => {
    try {
      await fetchData(`inventory/raw-material/${selectedProduct.id}/`, token, "DELETE");
      setSelectedProduct(null);
      toast({
        title: "Success",
        description: "Product deleted successfully.",
        variant: "success",
      })
      loadProducts()
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete product. Please try again.",
        variant: "destructive",
      })
    }
  }

  const addProduct = async (e) => {
    e.preventDefault()
    try {
      let k = newProduct
      if (newProduct.quantity_metric !== "Unit") {
        k = {
          name: newProduct.name,
          quantity: newProduct.quantity,
          quantity_metric: newProduct.quantity_metric,
          usage_metric: newProduct.usage_metric,
        }
      }
      await fetchData(`inventory/raw-material/?branch=${branch}`, token, "POST", k)
      toast({
        title: "Success",
        description: "Product added successfully.",
        variant: "success",
      })
      setNewProduct({ name: "", quantity: "", quantity_metric: "Kilogram", usage: 0 })
      setShowAddForm(false)
      loadProducts()
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to add product. Please try again.",
        variant: "destructive",
      })
    }
  }

  useEffect(() => {
    loadProducts()
  }, [])

  return (
    <div className="p-4 sm:p-6 lg:p-8 bg-background min-h-screen font-poppins">
      <div className="max-w-7xl mx-auto">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-8 gap-4">
          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-bold text-foreground">Current Inventory</h1>
          {perm?.raw_material?.can_create && (
            <button
              onClick={() => setShowAddForm(true)}
              className="bg-primary hover:bg-primary/90 text-primary-foreground font-bold py-2 px-4 sm:px-6 rounded-full flex items-center transition-all duration-300 shadow-lg hover:shadow-xl transform hover:scale-105"
            >
              <PlusCircle className="mr-2" size={20} />
              <span className="hidden sm:inline">Add Product</span>
              <span className="sm:hidden">Add</span>
            </button>
          )}
        </div>

        {loading ? (
          <div className="flex justify-center items-center h-64">
            <Loader2 className="animate-spin text-primary" size={48} />
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-6 lg:gap-8">
            <AnimatePresence>
              {products.map((product) => (
                <motion.div
                  key={product.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -20 }}
                  onClick={() => setSelectedProduct(product)}
                  className="bg-gray-50 text-card-foreground dark:bg-gray-900 rounded-lg overflow-hidden transition-all duration-300 hover:shadow-2xl transform hover:-translate-y-1 group cursor-pointer"
                >
                  <div className="p-4 sm:p-6 relative overflow-hidden">
                    <div className="absolute inset-0 bg-gradient-to-br from-primary/5 to-secondary/5 opacity-0 group-hover:opacity-100 transition-opacity duration-300"></div>
                    <div className="relative z-10">
                      <h2 className="text-xl sm:text-2xl font-semibold mb-3 truncate">{product.name}</h2>
                      <div className="flex items-center mb-2">
                        <Scale className="text-primary mr-2" size={18} />
                        <p className="text-muted-foreground text-sm sm:text-base">Quantity: {product.quantity}</p>
                      </div>
                      <div className="flex items-center mb-2">
                        <Package className="text-primary mr-2" size={18} />
                        <p className="text-muted-foreground text-sm sm:text-base">
                          Quantity Metric: {product.quantity_metric}
                        </p>
                      </div>
                      <div className="flex items-center">
                        <PackageOpen className="text-primary mr-2" size={18} />
                        <p className="text-muted-foreground text-sm sm:text-base">
                          Usage Metric: {product.usage_metric}
                        </p>
                      </div>
                    </div>
                    <div className="absolute bottom-1 right-1 text-4xl font-bold text-primary/10 group-hover:text-primary/40 dark:text-primary/20 transition-colors duration-300">
                      <Hash size={36} />
                    </div>
                  </div>
                  <div className="h-1 w-full bg-gradient-to-r from-primary/50 to-secondary/50"></div>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}

        <Dialog open={!!selectedProduct} onOpenChange={() => setSelectedProduct(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle className="text-2xl font-bold mb-4">{selectedProduct?.name} Stock Details</DialogTitle>
            </DialogHeader>
            <div className="space-y-4">
              {selectedProduct?.stock_details.map((detail, index) => (
                <div key={index} className="flex items-center justify-between p-4 bg-muted rounded-lg">
                  <div className="flex items-center gap-3">
                    <Warehouse className="text-primary" size={24} />
                    <span className="font-medium">{detail.stage}</span>
                  </div>
                  <span className="text-lg font-semibold">{detail.count}</span>
                </div>
              ))}
            </div>
            <Button variant="destructive" onClick={handleDelete}> <Trash /> Delete Product</Button>
          </DialogContent>
        </Dialog>

        <AnimatePresence>
          {showAddForm && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-background/80 backdrop-blur-sm flex justify-center items-center z-50 p-4"
            >
              <motion.div
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.9 }}
                className="bg-card text-card-foreground rounded-lg p-6 sm:p-8 w-full max-w-md shadow-2xl relative"
              >
                <button
                  onClick={() => setShowAddForm(false)}
                  className="absolute top-2 right-2 text-muted-foreground hover:text-foreground transition-colors duration-200"
                >
                  <X size={24} />
                </button>
                <h2 className="text-2xl sm:text-3xl font-bold mb-6 text-foreground">Add New Product</h2>
                <form onSubmit={addProduct} className="space-y-6">
                  <div>
                    <label htmlFor="name" className="block text-muted-foreground mb-2 text-sm">Name</label>
                    <input
                      type="text"
                      id="name"
                      value={newProduct.name}
                      onChange={(e) => setNewProduct({ ...newProduct, name: e.target.value })}
                      className="w-full px-4 py-2 rounded-md bg-input text-foreground border border-border focus:outline-none focus:ring-2 focus:ring-primary transition-all duration-200"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="quantity" className="block text-muted-foreground mb-2 text-sm">Quantity</label>
                    <input
                      type="number"
                      id="quantity"
                      value={newProduct.quantity}
                      onChange={(e) => setNewProduct({ ...newProduct, quantity: e.target.value })}
                      className="w-full px-4 py-2 rounded-md bg-input text-foreground border border-border focus:outline-none focus:ring-2 focus:ring-primary transition-all duration-200"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="quantity_metric" className="block text-muted-foreground mb-2 text-sm">Quantity metric</label>
                    <select
                      id="quantity_metric"
                      value={newProduct.quantity_metric}
                      onChange={(e) => setNewProduct({ ...newProduct, quantity_metric: e.target.value })}
                      className="w-full px-4 py-2 rounded-md bg-input text-foreground border border-border focus:outline-none focus:ring-2 focus:ring-primary transition-all duration-200"
                    >
                      {add_data?.quantity_metrics.map(data => 
                        <option value={data}>{data}</option>
                      )}
                    </select>
                  </div>
                  {(newProduct.quantity_metric==="Unit") && <div>
                    <label htmlFor="usage" className="block text-muted-foreground mb-2 text-sm">Usage</label>
                    <input
                      type="number"
                      id="usage"
                      value={newProduct.usage}
                      onChange={(e) => setNewProduct({ ...newProduct, usage: e.target.value })}
                      className="w-full px-4 py-2 rounded-md bg-input text-foreground border border-border focus:outline-none focus:ring-2 focus:ring-primary transition-all duration-200"
                    />
                  </div>}
                  <div>
                    <label htmlFor="usage_metric" className="block text-muted-foreground mb-2 text-sm">Usage metric</label>
                    <select
                      id="usage_metric"
                      value={newProduct.usage_metric}
                      onChange={(e) => setNewProduct({ ...newProduct, usage_metric: e.target.value })}
                      className="w-full px-4 py-2 rounded-md bg-input text-foreground border border-border focus:outline-none focus:ring-2 focus:ring-primary transition-all duration-200"
                    >
                      {add_data?.usage_metrics.map(data => 
                        <option value={data}>{data}</option>
                      )}
                    </select>
                  </div>
                  <div className="flex justify-end space-x-4">
                    <button
                      type="button"
                      onClick={() => setShowAddForm(false)}
                      className="px-6 py-2 text-muted-foreground hover:text-foreground transition-colors duration-300"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="px-6 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-all duration-300 shadow-md hover:shadow-lg transform hover:scale-105"
                    >
                      Add Product
                    </button>
                  </div>
                </form>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

