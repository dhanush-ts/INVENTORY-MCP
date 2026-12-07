import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Trash2 } from "lucide-react";
import { getFoodIcon } from "@/lib/food-icons";


export function MenuItemCard({ id, name, price, is_available, category, onDelete }) {
  const FoodIcon = getFoodIcon(category);

  return (
    <div className="border rounded-lg p-4 flex flex-col h-full">
      <div className="flex justify-between items-center mb-2">
        <h3 className="font-medium flex items-center">
          <FoodIcon className="w-5 h-5 mr-2 text-gray-500" />
          {name}
        </h3>
        <span className="text-green-600 font-semibold">${price.toFixed(2)}</span>
      </div>
      <Badge variant={is_available ? "success" : "destructive"} className="self-start mb-2">
        {is_available ? "Available" : "Unavailable"}
      </Badge>
      <div className="flex-grow" />
      <Button
        variant="outline"
        size="sm"
        className="mt-2 w-full text-red-500 hover:text-red-700 hover:bg-red-50"
        onClick={() => onDelete(id)}
      >
        <Trash2 className="w-4 h-4 mr-2" />
        Delete
      </Button>
    </div>
  );
}
