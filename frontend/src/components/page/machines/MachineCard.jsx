import React from "react"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Trash2, Thermometer, Sun, Sunset, Moon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"

export const MachineCard = ({ machine, fetchMachineCondition, deleteMachine, getTemperatureColor, all }) => {
  const condition = machine.recorded_on
    ? {
        recorded_on: machine.recorded_on,
        morning_value: machine.morning_value,
        afternoon_value: machine.afternoon_value,
        evening_value: machine.evening_value,
      }
    : null

  return (
    <Card
      key={machine.id}
      className={`w-full cursor-pointer ${!all && condition ? "flex" : ""}`}
      onClick={() => fetchMachineCondition(machine.id)}
    >
      <div className={`flex-1 ${!all && condition ? "border-r" : ""}`}>
        <CardHeader className="p-3">
          <div className="flex justify-between items-center">
            <CardTitle className="text-lg">{all?machine.name:machine.machine.name}</CardTitle>
            {/* <Button
              variant="ghost"
              size="icon"
              onClick={(e) => {
                e.stopPropagation()
                deleteMachine(machine.id)
              }}
            >
              <Trash2 className="h-4 w-4" />
            </Button> */}
          </div>
          <CardDescription>Temperature bound</CardDescription>
        </CardHeader>
        <CardContent className="p-4 pt-0">
          <div className="flex items-center justify-between">
            <Thermometer
              className={`h-12 w-12 ${getTemperatureColor(machine.normal_level, machine.lower_bound, machine.upper_bound, machine.normal_level)}`}
            />
            <div className="text-right">
              <p className="text-xl font-bold">
                {all?machine.normal_level:machine.machine.normal_level} {machine.metric}
              </p>
              <p className="text-xs text-muted-foreground">Normal Level</p>
            </div>
          </div>
        </CardContent>
        <CardFooter className="p-4 pt-0">
          <div className="flex justify-between w-full text-xs">
            <div>
              <p className="font-semibold">Lower</p>
              <p className="text-blue-500">
                {all?machine.lower_bound:machine.machine.lower_bound} {machine.metric}
              </p>
            </div>
            <div className="text-center">
              <p className="font-semibold">Normal</p>
              <p
                className={getTemperatureColor(
                  machine.normal_level,
                  machine.lower_bound,
                  machine.upper_bound,
                  machine.normal_level,
                )}
              >
                {all?machine.normal_level:machine.machine.normal_level} {machine.metric}
              </p>
            </div>
            <div className="text-right">
              <p className="font-semibold">Upper</p>
              <p className="text-red-500">
                {all?machine.upper_bound:machine.machine.upper_bound} {machine.metric}
              </p>
            </div>
          </div>
        </CardFooter>
      </div>
      {!all && condition && (
        <div className="flex-1 p-4">
          <h3 className="font-semibold mb-2">Today's Readings</h3>
          <p className="text-xs text-muted-foreground mb-2">{condition.recorded_on}</p>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="flex items-center">
                <Sun className="h-4 w-4 mr-1" /> Morning
              </span>
              <span className="font-semibold">
                {condition.morning_value} {machine.metric}
              </span>
            </div>
            <Separator />
            <div className="flex items-center justify-between">
              <span className="flex items-center">
                <Sunset className="h-4 w-4 mr-1" /> Afternoon
              </span>
              <span className="font-semibold">
                {condition.afternoon_value} {machine.metric}
              </span>
            </div>
            <Separator />
            <div className="flex items-center justify-between">
              <span className="flex items-center">
                <Moon className="h-4 w-4 mr-1" /> Evening
              </span>
              <span className="font-semibold">
                {condition.evening_value} {machine.metric}
              </span>
            </div>
          </div>
        </div>
      )}
    </Card>
  )
}

