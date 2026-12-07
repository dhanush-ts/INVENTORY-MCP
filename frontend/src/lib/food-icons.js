import { Pizza, Coffee, IceCream, Sandwich, Salad, Utensils } from "lucide-react";

const foodIcons = {
  pizza: Pizza,
  coffee: Coffee,
  dessert: IceCream,
  sandwich: Sandwich,
  salad: Salad,
  default: Utensils,
};

export function getFoodIcon(category) {
  return foodIcons[category.toLowerCase()] || foodIcons.default;
}
