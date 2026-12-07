import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Minus, Plus, ShoppingCart, X, CreditCard, ChevronDown, ChevronUp, Utensils } from 'lucide-react';
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import NumberFlow from "@number-flow/react";
import { api } from "@/api";
import { useToast } from "@/hooks/use-toast";

export default function CheckoutInteraction() {
    const [products, setProducts] = useState([]);
    const { toast } = useToast();
    const [cart, setCart] = useState([]);
    const [expandedProduct, setExpandedProduct] = useState(null);

    useEffect(() => {
        fetchProducts();
    }, []);

    const fetchProducts = async () => {
        try {
            const jwt = JSON.parse(localStorage.getItem('jwt'));
            const response = await fetch(`${api}order/menu-item/?branch=${JSON.parse(localStorage.getItem("branch"))}`, {
                headers: {
                    'Authorization': `Bearer ${jwt}`
                }
            });
            const data = await response.json();
            if(response.statusCode==403) {
                
                return <h1>No permission</h1>
            }
            setProducts(data);
            console.log(data);
        } catch (error) {
            console.error("Error fetching products:", error);
        }
    };

    const addToCart = (product) => {
        setCart((currentCart) => {
            const existingItem = currentCart.find(item => item.id === product.id);
            if (existingItem) {
                return currentCart.map(item =>
                    item.id === product.id ? { ...item, quantity: item.quantity + 1 } : item
                );
            }
            return [...currentCart, { ...product, quantity: 1, excludedIngredients: [] }];
        });
    };

    const removeFromCart = (productId) => {
        setCart(currentCart => currentCart.filter(item => item.id !== productId));
    };

    const updateQuantity = (productId, delta) => {
        setCart(currentCart =>
            currentCart.map(item => {
                if (item.id === productId) {
                    const newQuantity = item.quantity + delta;
                    return newQuantity > 0 ? { ...item, quantity: newQuantity } : item;
                }
                return item;
            })
        );
    };

    const toggleIngredient = (productId, ingredientId) => {
        setCart(currentCart =>
            currentCart.map(item => {
                if (item.id === productId) {
                    const excludedIngredients = item.excludedIngredients.includes(ingredientId)
                        ? item.excludedIngredients.filter(id => id !== ingredientId)
                        : [...item.excludedIngredients, ingredientId];
                    return { ...item, excludedIngredients };
                }
                return item;
            })
        );
    };

    const handleCheckout = async () => {
        try {
            const jwt = JSON.parse(localStorage.getItem('jwt'));
            const orderData = cart.map(item => ({
                id: item.id,
                quantity: item.quantity,
                excluded_ingredients: item.excludedIngredients
            }));

            console.log(orderData)

            const response = await fetch(`${api}order/customer-order/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${jwt}`
                },
                body: JSON.stringify(orderData)
            });

            if (response.ok) {
                setCart([]);
                toast({
                    title: "Success",
                    variant: "success",
                    description: "Order placed successfully"
                })
            } else {
                alert('Stock Items NOT available.');
            }
        } catch (error) {
            console.error("Error placing order:", error);
            alert('An error occurred while placing the order.');
        }
    };

    const totalItems = cart.reduce((sum, item) => sum + item.quantity, 0);
    const totalPrice = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);

    return (
        <div className="w-full max-w-6xl mx-auto">
            <div className="flex gap-6">
                {/* Products List */}
                <div className="flex-1 space-y-3">
                    {products && products.map((product) => (
                        <motion.div
                            key={product.id}
                            layout
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ duration: 0.2 }}
                            className={cn(
                                "group",
                                "p-4 rounded-xl",
                                "bg-white dark:bg-zinc-900",
                                "border border-zinc-200 dark:border-zinc-800",
                                "hover:border-zinc-300 dark:hover:border-zinc-700",
                                "transition-all duration-200"
                            )}
                        >
                            <div className="flex items-center justify-between">
                                <div className="flex items-center gap-3">
                                    <div
                                        className={cn(
                                            "relative w-12 h-12 rounded-lg overflow-hidden",
                                            "bg-zinc-100 dark:bg-zinc-800",
                                            "transition-colors duration-200",
                                            "group-hover:bg-zinc-200 dark:group-hover:bg-zinc-700"
                                        )}
                                    >
                                        {/* Placeholder image */}
                                        <div className="w-full h-full flex items-center justify-center bg-primary">
                                            <Utensils className="text-white" />
                                        </div>
                                    </div>
                                    <div>
                                        <h3 className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
                                            {product.name}
                                        </h3>
                                        <div className="text-sm text-zinc-500 dark:text-zinc-400">
                                            ${product.price}
                                        </div>
                                    </div>
                                </div>
                                {product?.is_available ? (<div className="flex items-center gap-2">
                                    <Button
                                        size="sm"
                                        variant="success"
                                        onClick={() => addToCart(product)}
                                        className="gap-1.5"
                                    >
                                        <Plus className="w-3.5 h-3.5 text-white" />
                                        Add
                                    </Button>
                                    <Button
                                        size="sm"
                                        variant="outline"
                                        className="gap-1.5"
                                        onClick={() => setExpandedProduct(expandedProduct === product.id ? null : product.id)}
                                    >Remove ingredients
                                        {expandedProduct === product.id ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                                    </Button>
                                </div>) : <div className="cursor-not-allowed"><Button variant="destructive" disabled>Not availabile</Button></div>}
                            </div>
                            <AnimatePresence>
                                {expandedProduct === product.id && (
                                    <motion.div
                                        initial={{ opacity: 0, height: 0 }}
                                        animate={{ opacity: 1, height: 'auto' }}
                                        exit={{ opacity: 0, height: 0 }}
                                        transition={{ duration: 0.3 }}
                                        className="mt-4 space-y-2 overflow-hidden"
                                    >
                                        <h4 className="text-sm font-medium text-zinc-900 dark:text-zinc-100">Ingredients:</h4>
                                        {product.ingredients.map((ingredient) => (
                                            <div key={ingredient.id} className="flex items-center gap-2">
                                                <input
                                                    type="checkbox"
                                                    id={`ingredient-${product.id}-${ingredient.id}`}
                                                    checked={!cart.find(item => item.id === product.id)?.excludedIngredients.includes(ingredient.id)}
                                                    onChange={() => toggleIngredient(product.id, ingredient.id)}
                                                    className="rounded border-zinc-300 text-blue-600 focus:ring-blue-500"
                                                />
                                                <label htmlFor={`ingredient-${product.id}-${ingredient.id}`} className="text-sm text-zinc-600 dark:text-zinc-400">
                                                    {ingredient.name} ({ingredient.usage} {ingredient.usage_metric})
                                                </label>
                                            </div>
                                        ))}
                                    </motion.div>
                                )}
                            </AnimatePresence>
                        </motion.div>
                    ))}
                </div>

                {/* Cart */}
                <motion.div
                    initial={{ opacity: 0, x: 20 }}
                    animate={{ opacity: 1, x: 0 }}
                    className={cn(
                        "w-80 flex flex-col",
                        "p-4 rounded-xl",
                        "bg-white dark:bg-zinc-900",
                        "border border-zinc-200 dark:border-zinc-800",
                        "sticky top-4",
                        "max-h-[32rem]"
                    )}
                >
                    {/* Cart Header */}
                    <div className="flex items-center gap-2 mb-3">
                        <ShoppingCart className="w-4 h-4 text-zinc-500" />
                        <h2 className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
                            Cart ({totalItems})
                        </h2>
                    </div>

                    {/* Cart Items */}
                    <motion.div
                        className={cn(
                            "flex-1 overflow-y-auto",
                            "min-h-0",
                            "-mx-4 px-4",
                            "space-y-3"
                        )}
                    >
                        <AnimatePresence initial={false} mode="popLayout">
                            {cart.map((item) => (
                                <motion.div
                                    key={item.id}
                                    layout
                                    initial={{ opacity: 0, scale: 0.96 }}
                                    animate={{ opacity: 1, scale: 1 }}
                                    exit={{ opacity: 0, scale: 0.96 }}
                                    transition={{
                                        opacity: { duration: 0.2 },
                                        layout: { duration: 0.2 },
                                    }}
                                    className={cn(
                                        "flex items-center gap-3",
                                        "p-2 rounded-lg",
                                        "bg-zinc-50 dark:bg-zinc-800/50",
                                        "mb-3"
                                    )}
                                >
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center justify-between">
                                            <span className="text-sm font-medium text-zinc-900 dark:text-zinc-100 truncate">
                                                {item.name}
                                            </span>
                                            <motion.button
                                                whileHover={{ scale: 1.1 }}
                                                whileTap={{ scale: 0.95 }}
                                                onClick={() => removeFromCart(item.id)}
                                                className="p-1 rounded-md hover:bg-zinc-200 dark:hover:bg-zinc-700"
                                            >
                                                <X className="w-3 h-3 text-zinc-400" />
                                            </motion.button>
                                        </div>
                                        <div className="flex items-center justify-between mt-1">
                                            <div className="flex items-center gap-1">
                                                <motion.button
                                                    whileHover={{ scale: 1.1 }}
                                                    whileTap={{ scale: 0.95 }}
                                                    onClick={() => updateQuantity(item.id, -1)}
                                                    className="p-1 rounded-md hover:bg-zinc-200 dark:hover:bg-zinc-700"
                                                >
                                                    <Minus className="w-3 h-3" />
                                                </motion.button>
                                                <motion.span
                                                    layout
                                                    className="text-xs text-zinc-600 dark:text-zinc-400 w-4 text-center"
                                                >
                                                    {item.quantity}
                                                </motion.span>
                                                <motion.button
                                                    whileHover={{ scale: 1.1 }}
                                                    whileTap={{ scale: 0.95 }}
                                                    onClick={() => updateQuantity(item.id, 1)}
                                                    className="p-1 rounded-md hover:bg-zinc-200 dark:hover:bg-zinc-700"
                                                >
                                                    <Plus className="w-3 h-3" />
                                                </motion.button>
                                            </div>
                                            <motion.span
                                                layout
                                                className="text-xs text-zinc-500 dark:text-zinc-400"
                                            >
                                                ${(item.price * item.quantity).toFixed(2)}
                                            </motion.span>
                                        </div>
                                    </div>
                                </motion.div>
                            ))}
                        </AnimatePresence>
                    </motion.div>

                    {/* Cart Summary */}
                    <motion.div
                        layout
                        className={cn(
                            "pt-3 mt-3",
                            "border-t border-zinc-200 dark:border-zinc-800",
                            "bg-white dark:bg-zinc-900"
                        )}
                    >
                        <div className="flex items-center justify-between mb-3">
                            <span className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
                                Total
                            </span>
                            <motion.span
                                layout
                                className="text-sm font-semibold text-zinc-900 dark:text-zinc-100"
                            >
                                <NumberFlow value={totalPrice} />
                            </motion.span>
                        </div>
                        <Button size="sm" variant="success" className="w-full gap-2" onClick={handleCheckout}>
                            <CreditCard className="w-4 h-4" />
                            Checkout
                        </Button>
                    </motion.div>
                </motion.div>
            </div>
        </div>
    );
}
