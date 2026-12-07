"use client";

import React from "react";
import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  DialogDescription,
} from "@/components/ui/dialog";
import { Loader2, Plus, Trash2, AlertCircle, PlusCircle, Utensils, UploadCloud } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { api } from "@/api";

export const CreateProduct = () => {
  const { toast } = useToast();
  const branch = JSON.parse(localStorage.getItem("branch") || "2");
  const token = JSON.parse(localStorage.getItem("jwt") || "");

  // State management
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [isUploadDialogOpen, setIsUploadDialogOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [uploadFile, setUploadFile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [products, setProducts] = useState([]);
  const [menuItems, setMenuItems] = useState([]);
  const [errors, setErrors] = useState({});
  const [selectedItem, setSelectedItem] = useState(null); // New state for selected item

  const [newProduct, setNewProduct] = useState({
    name: "",
    price: "",
    ingredients: [{ raw_material: "", usage: "" }],
  });

  // Fetch raw materials
  useEffect(() => {
    const loadProducts = async () => {
      try {
        setLoading(true);
        const response = await fetch(`${api}inventory/raw-material/?branch=${branch}`, {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });
        if (!response.ok) throw new Error("Failed to fetch raw materials");
        const data = await response.json();
        setProducts(data);
      } catch (error) {
        toast({
          title: "Error",
          description: "Failed to load raw materials. Please refresh the page.",
          variant: "destructive",
        });
      } finally {
        setLoading(false);
      }
    };

    loadProducts();
  }, [branch, token, api, toast]);

  // Fetch menu items
  useEffect(() => {
    const fetchMenuItems = async () => {
      try {
        const response = await fetch(`${api}order/menu-item/?branch=${branch}`, {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });
        if (!response.ok) throw new Error("Failed to fetch menu items");
        const data = await response.json();
        setMenuItems(Array.isArray(data) ? data : []);
      } catch (error) {
        toast({
          title: "Error",
          description: "Failed to load menu items",
          variant: "destructive",
        });
      }
    };

    fetchMenuItems();
  }, [branch, token, api, toast]);

  const validateForm = () => {
    const newErrors = {};
    if (!newProduct.name.trim()) newErrors.name = "Product name is required";
    if (!newProduct.price || Number(newProduct.price) <= 0) newErrors.price = "Valid price is required";

    const ingredientErrors = newProduct.ingredients.map((ingredient) => {
      const error = {};
      if (!ingredient.raw_material) error.raw_material = "Material is required";
      if (!ingredient.usage || Number(ingredient.usage) <= 0) error.usage = "Valid usage amount is required";
      return error;
    });

    if (ingredientErrors.some((error) => Object.keys(error).length > 0)) {
      newErrors.ingredients = ingredientErrors;
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleCreateProduct = async () => {
    if (!validateForm()) {
      toast({
        title: "Validation Error",
        description: "Please check all required fields",
        variant: "destructive",
      });
      return;
    }

    setSubmitting(true);
    try {
      const response = await fetch(`${api}order/menu-item/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(newProduct),
      });

      if (!response.ok) throw new Error("Failed to create product");

      const createdProduct = await response.json();
      setMenuItems((prev) => [...prev, createdProduct]);
      setIsCreateDialogOpen(false);

      toast({
        title: "Success",
        description: "Product created successfully",
      });

      setNewProduct({
        name: "",
        price: "",
        ingredients: [{ raw_material: "", usage: "" }],
      });
      setErrors({});
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to create product",
        variant: "destructive",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleUpload = async (event) => {
    event.preventDefault();
    if (!uploadFile) return;

    const form = new FormData();
    form.append("file", uploadFile);

    try {
      const response = await fetch(`${api}order/menu-item-excel/?branch=${branch}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: form,
      });

      if (!response.ok) throw new Error("Upload failed");

      toast({
        title: "Success",
        description: "Excel file uploaded successfully",
      });
      setIsUploadDialogOpen(false);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to upload file",
        variant: "destructive",
      });
    }
  };

  const deleteMenuItem = async (id) => {
    try {
      const response = await fetch(`${api}order/menu-item/${id}/?branch=${branch}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) throw new Error("Failed to delete menu item");

      setMenuItems((prev) => prev.filter((item) => item.id !== id));
      if (selectedItem?.id === id) {
        setSelectedItem(null); // Close the dialog if the deleted item was selected
      }
      toast({
        title: "Success",
        description: "Menu item deleted successfully",
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete menu item",
        variant: "destructive",
      });
    }
  };

  const filteredMenuItems = menuItems.filter((item) =>
    item.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-center gap-4">
        <h1 className="text-3xl font-bold tracking-tight">Menu Management</h1>
        <div className="flex gap-4">
          <Dialog open={isUploadDialogOpen} onOpenChange={setIsUploadDialogOpen}>
            <DialogTrigger asChild>
              <Button>
                <UploadCloud className="mr-2 h-4 w-4" />
                Upload Excel
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Upload Menu Items</DialogTitle>
                <DialogDescription>
                  Upload an Excel file containing menu items. Please ensure the file follows the correct format.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={handleUpload} className="space-y-4">
                <div className="grid w-full max-w-sm items-center gap-1.5">
                  <Label htmlFor="file">Excel File</Label>
                  <Input
                    id="file"
                    type="file"
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    accept=".xlsx,.xls"
                    required
                  />
                </div>
                <DialogFooter>
                  <Button type="submit" disabled={!uploadFile}>
                    Upload
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>

          <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
            <DialogTrigger asChild>
              <Button>
                <PlusCircle className="mr-2 h-4 w-4" />
                Create Product
              </Button>
            </DialogTrigger>
            <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
              <DialogHeader>
                <DialogTitle>Create New Product</DialogTitle>
              </DialogHeader>

              {products.length === 0 && (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" />
                  <AlertDescription>
                    No raw materials found. Please add raw materials before creating a product.
                  </AlertDescription>
                </Alert>
              )}

              <div className="grid gap-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="name">Product Name</Label>
                    <Input
                      id="name"
                      value={newProduct.name}
                      onChange={(e) => setNewProduct((prev) => ({ ...prev, name: e.target.value }))}
                      className={errors.name ? "border-destructive" : ""}
                    />
                    {errors.name && <p className="text-sm text-destructive">{errors.name}</p>}
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="price">Price</Label>
                    <Input
                      id="price"
                      type="number"
                      value={newProduct.price}
                      onChange={(e) => setNewProduct((prev) => ({ ...prev, price: e.target.value }))}
                      min="0"
                      step="0.01"
                      className={errors.price ? "border-destructive" : ""}
                    />
                    {errors.price && <p className="text-sm text-destructive">{errors.price}</p>}
                  </div>
                </div>

                <div className="space-y-4">
                  {newProduct.ingredients.map((ingredient, index) => (
                    <div key={index} className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <Label>Raw Material</Label>
                        <Select
                          value={ingredient.raw_material}
                          onValueChange={(value) => {
                            const newIngredients = [...newProduct.ingredients];
                            newIngredients[index].raw_material = value;
                            setNewProduct((prev) => ({ ...prev, ingredients: newIngredients }));
                          }}
                        >
                          <SelectTrigger
                            className={errors.ingredients?.[index]?.raw_material ? "border-destructive" : ""}
                          >
                            <SelectValue placeholder="Select material" />
                          </SelectTrigger>
                          <SelectContent>
                            {products.map((product) => (
                              <SelectItem key={product.id} value={product.id.toString()}>
                                {product.name} ({product.quantity} {product.quantity_metric})
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        {errors.ingredients?.[index]?.raw_material && (
                          <p className="text-sm text-destructive">{errors.ingredients[index].raw_material}</p>
                        )}
                      </div>

                      <div className="space-y-2">
                        <Label>Usage Amount</Label>
                        <div className="flex gap-2">
                          <Input
                            type="number"
                            value={ingredient.usage}
                            onChange={(e) => {
                              const newIngredients = [...newProduct.ingredients];
                              newIngredients[index].usage = e.target.value;
                              setNewProduct((prev) => ({ ...prev, ingredients: newIngredients }));
                            }}
                            min="0"
                            step="0.01"
                            className={errors.ingredients?.[index]?.usage ? "border-destructive" : ""}
                          />
                          <Button
                            size="icon"
                            variant="destructive"
                            onClick={() => {
                              if (newProduct.ingredients.length > 1) {
                                setNewProduct((prev) => ({
                                  ...prev,
                                  ingredients: prev.ingredients.filter((_, i) => i !== index),
                                }));
                              }
                            }}
                            disabled={newProduct.ingredients.length === 1}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                        {errors.ingredients?.[index]?.usage && (
                          <p className="text-sm text-destructive">{errors.ingredients[index].usage}</p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="flex flex-col sm:flex-row justify-between gap-4">
                  <Button
                    variant="outline"
                    onClick={() => {
                      setNewProduct((prev) => ({
                        ...prev,
                        ingredients: [...prev.ingredients, { raw_material: "", usage: "" }],
                      }));
                    }}
                    disabled={products.length === 0}
                  >
                    <Plus className="mr-2 h-4 w-4" />
                    Add Ingredient
                  </Button>

                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      onClick={() => {
                        setNewProduct({
                          name: "",
                          price: "",
                          ingredients: [{ raw_material: "", usage: "" }],
                        });
                        setErrors({});
                      }}
                    >
                      Reset
                    </Button>
                    <Button onClick={handleCreateProduct} disabled={submitting || products.length === 0}>
                      {submitting ? (
                        <>
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          Creating...
                        </>
                      ) : (
                        "Create Product"
                      )}
                    </Button>
                  </div>
                </div>
              </div>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      <div className="w-full max-w-sm">
        <Input
          type="text"
          placeholder="Search menu items..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Menu Items</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredMenuItems.map((item) => (
              <div
                key={item.id}
                className="flex items-start gap-4 p-4 rounded-lg border bg-card cursor-pointer hover:bg-accent"
                onClick={() => setSelectedItem(item)}
              >
                <div className="flex-shrink-0 w-12 h-12 flex items-center justify-center bg-primary/10 rounded-lg">
                  <Utensils className="h-5 w-5 text-primary" />
                </div>
                <div className="flex-grow min-w-0">
                  <div className="flex justify-between items-center mb-2">
                    <h3 className="font-medium truncate">{item.name}</h3>
                    <span className="text-green-600 font-medium">${item.price}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span
                      className={`text-xs px-2 py-1 rounded-full ${
                        item.is_available ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"
                      }`}
                    >
                      {item.is_available ? "Available" : "Unavailable"}
                    </span>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={(e) => {
                        e.stopPropagation();
                        deleteMenuItem(item.id);
                      }}
                      className="text-destructive hover:text-destructive/90"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Dialog for showing ingredients */}
      <Dialog open={!!selectedItem} onOpenChange={() => setSelectedItem(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{selectedItem?.name} Ingredients</DialogTitle>
          </DialogHeader>
          <div className="mt-4">
            <ul className="space-y-2">
              {selectedItem?.ingredients.map((ingredient, index) => (
                <li key={index} className="flex justify-between">
                  <span>{ingredient.name}</span>
                  <span>{ingredient.usage} {ingredient.usage_metric}</span>
                </li>
              ))}
            </ul>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};