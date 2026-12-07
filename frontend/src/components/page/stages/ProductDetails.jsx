import React, { useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import DatePicker from "react-datepicker";
import "react-datepicker/dist/react-datepicker.css";
import { format } from "date-fns";
import { CalendarIcon } from 'lucide-react';

export const ProductDetailsPopup = ({ product, onClose, onUpdate, conditions }) => {
  const [editedProduct, setEditedProduct] = useState(product);
  const [date, setDate] = useState(new Date(product.expiry_at));

  const handleChange = (e) => {
    const { name, value } = e.target;
    setEditedProduct(prev => ({
      ...prev,
      [name]: name === 'available_percent' ? parseInt(value) : value,
    }));
  };

  const handleSelectChange = (name, value) => {
    setEditedProduct(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleDateChange = (newDate) => {
    setDate(newDate);
    setEditedProduct(prev => ({
      ...prev,
      expiry_at: format(newDate, "yyyy-MM-dd'T'HH:mm:ss")
    }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    onUpdate(editedProduct);
  };

  return (
    <Dialog open={true} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[400px]">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold">Edit Product Details</DialogTitle>
          <DialogDescription>
            Make changes to your product here. <br /> Click save when you're done.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div>
                <Label className="font-medium">Name</Label>
                <p className="truncate">{editedProduct.raw_material.name}</p>
              </div>
              <div>
                <Label className="font-medium">Quantity</Label>
                <p>{editedProduct.raw_material.quantity} {editedProduct.raw_material.metric}</p>
              </div>
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="condition" className="text-sm font-medium">Condition</Label>
            <Select
              onValueChange={(value) => handleSelectChange('condition', value)}
              defaultValue={editedProduct.condition}
            >
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Select condition" />
              </SelectTrigger>
              <SelectContent>
                {conditions.map((condition) => (
                  <SelectItem key={condition} value={condition} >
                    {condition}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label className="text-sm font-medium">Expiry Date and Time</Label>
            <div className="relative">
              <DatePicker
                selected={date}
                onChange={handleDateChange}
                showTimeSelect
                timeFormat="HH:mm"
                timeIntervals={15}
                timeCaption="Time"
                dateFormat="MMM d, yyyy h:mm aa"
                className="w-full p-2 dark:bg-gray-900 text-sm border rounded-md"
              />
              <CalendarIcon className="absolute right-3 top-1/2 transform -translate-y-1/2 text-gray-400 h-4 w-4" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1">
              <Label htmlFor="cost" className="text-sm font-medium">Cost</Label>
              <Input
                id="cost"
                name="cost"
                type="number"
                value={editedProduct.cost}
                onChange={handleChange}
                className="text-sm"
                min="0"
                
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="available_percent" className="text-sm font-medium">Available %</Label>
              <Input
                id="available_percent"
                name="available_percent"
                type="number"
                value={editedProduct.available_percent}
                onChange={handleChange}
                className="text-sm"
              />
            </div>
          </div>
          <DialogFooter>
            <Button type="submit" className="w-full">Save changes</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};

