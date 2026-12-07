import React, { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api } from '@/api';

export const AddProductPopup = ({ onClose, onAdd }) => {
  const [product, setProduct] = useState({ name: '', quantity: '', metric: '' });
  const [metrics, setMetrics] = useState([]);

  useEffect(() => {
    const data = JSON.parse(localStorage.getItem('data') || '{}');
    setMetrics(data.metrics || []);
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setProduct(prev => ({ ...prev, [name]: value }));
  };

  const handleSelectChange = (value) => {
    setProduct(prev => ({ ...prev, metric: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const branch = JSON.parse(localStorage.getItem('branch'));
    const jwt = JSON.parse(localStorage.getItem('jwt'));

    try {
      const response = await fetch(`${api}inventory/raw-material/?branch=${branch}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${jwt}`,
        },
        body: JSON.stringify(product),
      });

      if (!response.ok) throw new Error('Failed to add product');

      const newProduct = await response.json();
      onAdd(newProduct);
      onClose();
    } catch (error) {
      console.error('Error adding product:', error);
    }
  };

  return (
    <Dialog open={true} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[400px]">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold">Add New Product</DialogTitle>
          <DialogDescription>
            Enter the details of the new product. Click save when you're done.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name" className="text-sm font-medium">Name</Label>
            <Input
              id="name"
              name="name"
              value={product.name}
              onChange={handleChange}
              className="text-sm"
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="quantity" className="text-sm font-medium">Quantity</Label>
            <Input
              id="quantity"
              name="quantity"
              type="number"
              value={product.quantity}
              onChange={handleChange}
              className="text-sm"
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="metric" className="text-sm font-medium">Metric</Label>
            <Select onValueChange={handleSelectChange} value={product.metric}>
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Select metric" />
              </SelectTrigger>
              <SelectContent>
                {metrics.map((metric) => (
                  <SelectItem key={metric} value={metric}>
                    {metric}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <DialogFooter>
            <Button type="submit" className="w-full">Add Product</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};
