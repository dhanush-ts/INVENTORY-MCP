"use client"

import { useState } from "react"
import { motion } from "framer-motion"
import { Trash2, Edit2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"


export function MenuItem({ item, onDelete, onEdit }) {
  const [isOpen, setIsOpen] = useState(false)

  const getFoodEmoji = (name) => {
    const emojiMap = {
      burger: "🍔",
      pizza: "🍕",
      shawarma: "🌯",
      sandwich: "🥪",
      salad: "🥗",
      fries: "🍟",
      chicken: "🍗",
      fish: "🐟",
      sushi: "🍣",
      pasta: "🍝",
    }
    return emojiMap[name.toLowerCase()] || "🍽️"
  }

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 50 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -50 }}
      className="bg-white dark:bg-gray-800 rounded-lg shadow-lg overflow-hidden transform transition-all duration-300 hover:scale-105"
    >
      <div className="p-6">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-2xl font-bold flex items-center gap-2">
            <span role="img" aria-label="food" className="text-4xl">
              {getFoodEmoji(item.name)}
            </span>
            {item.name}
          </h3>
          <span className="text-3xl font-bold text-green-600 dark:text-green-400">${item.price}</span>
        </div>
        <div className="flex justify-between items-center">
          <span
            className={`px-3 py-1 rounded-full text-sm font-semibold ${
              item.is_available
                ? "bg-green-100 text-green-800 dark:bg-green-800 dark:text-green-100"
                : "bg-red-100 text-red-800 dark:bg-red-800 dark:text-red-100"
            }`}
          >
            {item.is_available ? "Available" : "Unavailable"}
          </span>
          <div className="flex gap-2">
            <Dialog open={isOpen} onOpenChange={setIsOpen}>
              <DialogTrigger asChild>
                <Button variant="outline" size="sm">
                  View Details
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>{item.name} Details</DialogTitle>
                </DialogHeader>
                <div className="mt-4">
                  <h4 className="font-semibold mb-2">Ingredients:</h4>
                  <ul className="list-disc pl-5">
                    {item.ingredients.map((ing, index) => (
                      <li key={index}>
                        {ing.name}: {ing.usage} {ing.usage_metric}
                      </li>
                    ))}
                  </ul>
                </div>
              </DialogContent>
            </Dialog>
            <Button variant="outline" size="icon" onClick={() => onEdit(item.id)}>
              <Edit2 className="w-4 h-4" />
            </Button>
            <Button variant="destructive" size="icon" onClick={() => onDelete(item.id)}>
              <Trash2 className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

