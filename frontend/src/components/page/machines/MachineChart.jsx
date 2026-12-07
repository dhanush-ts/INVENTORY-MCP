import { TrendingUp, TrendingDown } from "lucide-react";
import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";

export function MachineChart({ data, machine }) {
  // Calculate average value per day
  const chartData = data.map((record) => ({
    date: record.recorded_on,
    average: (record.morning_value + record.afternoon_value + record.evening_value) / 3,
  }));

  // Calculate trend based on average
  const latestValue = chartData[chartData.length - 1]?.average || 0;
  const previousValue = chartData[chartData.length - 2]?.average || 0;
  const changePercentage = chartData.length < 2 
    ? "0.0" 
    : (((latestValue - previousValue) / previousValue) * 100).toFixed(1);

  const chartConfig = {
    average: {
      label: "Daily Average",
      color: "hsl(var(--chart-1))", // Single color for the average line
    },
  };

  // Calculate min and max for Y-axis
  const allAverages = chartData.map((d) => d.average);
  const minValue = Math.min(...allAverages);
  const maxValue = Math.max(...allAverages);

  // Add padding to Y-axis
  const yAxisPadding = (maxValue - minValue) * 0.1 || 1; // Avoid 0 padding if all values are the same
  const yAxisMin = Math.max(0, minValue - yAxisPadding);
  const yAxisMax = maxValue + yAxisPadding;

  return (
    <Card>
      <CardHeader>
        <div className="flex gap-24 font-poppins">
          <div>
            <CardTitle className="w-64 mb-2">{machine.name} Condition Chart</CardTitle>
            <CardDescription>Last 10 days average record</CardDescription>
          </div>
          <div className="flex w-full items-start font-poppins gap-24 text-sm">
            <div className="grid gap-1">
              <div className="flex gap-6">
                <div className="font-medium">Daily Average</div>
                <div className="flex items-center gap-1">
                  {Number.parseFloat(changePercentage) > 0 ? (
                    <TrendingUp className="h-4 w-4 text-green-500" />
                  ) : (
                    <TrendingDown className="h-4 w-4 text-red-500" />
                  )}
                  <span className={Number.parseFloat(changePercentage) > 0 ? "text-green-500" : "text-red-500"}>
                    {Math.abs(Number.parseFloat(changePercentage))}%
                  </span>
                </div>
              </div>
              <div className="text-muted-foreground">
                Current: {latestValue.toFixed(1)} {machine.metric}
              </div>
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <ChartContainer config={chartConfig} className="w-full h-[300px]">
          <LineChart width={300} height={300} data={chartData} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
            <CartesianGrid vertical={false} />
            <XAxis
              dataKey="date"
              tickLine={false}
              tickMargin={8}
              tickFormatter={(value) => value.slice(5)}
            />
            <YAxis
              domain={[yAxisMin, yAxisMax]}
              tickFormatter={(value) => Math.round(value)}
              width={40}
            />
            <ChartTooltip
              content={
                <ChartTooltipContent
                  className="w-[200px]"
                  labelFormatter={(value) =>
                    new Date(value).toLocaleDateString("en-US", {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })
                  }
                />
              }
            />
            <Line
              type="monotone"
              dataKey="average"
              stroke="var(--color-average)"
              strokeWidth={2}
              dot={{ fill: "var(--color-average)", r: 4 }}
            />
          </LineChart>
        </ChartContainer>
      </CardContent>
    </Card>
  );
}