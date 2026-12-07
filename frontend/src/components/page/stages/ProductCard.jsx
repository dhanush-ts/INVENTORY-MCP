import React from 'react';
import { Draggable } from 'react-beautiful-dnd';
import { GripVertical, Calendar, Package, DollarSign, LocateIcon, LocateFixed, MapPin } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';

export const ProductCard = ({ item, index, onClick }) => {
  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return formatDistanceToNow(date, { addSuffix: true });
  };

  const getConditionColor = (condition) => {
    if(!condition) return 'bg-gray-500 text-white dark:bg-gray-600'
    
    switch (condition.toLowerCase()) {
      case 'good':
        return 'bg-green-500 text-white dark:bg-green-600';
      case 'expired':
        return 'bg-red-500 text-white dark:bg-red-600';
      default:
        return 'bg-gray-500 text-white dark:bg-gray-600';
    }
  };

  return (
    <Draggable draggableId={String(item.id)} index={index}>
      {(provided) => (
        <div
          ref={provided.innerRef}
          {...provided.draggableProps}
          className="bg-white dark:bg-gray-800 rounded-md shadow-sm p-2 flex flex-col items-start space-y-1 cursor-pointer hover:shadow-md transition-all duration-300 border border-gray-200 dark:border-gray-700 relative"
          onClick={onClick}
        >
          <div className={`absolute top-0 right-0 px-1.5 py-0.5 rounded-tr-md rounded-bl-md text-[8px] font-medium ${getConditionColor(item.condition)}`}>
            {item.condition}
          </div>

          <div className='flex justify-between w-5/6'>
            <div className="flex items-center w-full pr-4">
              <div {...provided.dragHandleProps} className="cursor-move mr-1">
                <GripVertical size={12} className="text-gray-400 dark:text-gray-500" />
              </div>
              <h3 className="font-semibold text-xs truncate flex-grow text-gray-800 dark:text-gray-200">{item.raw_material.name}</h3>
            </div>
            <div className='flex text-[10px] w-48 text-gray-500 dark:text-gray-400'>
              <MapPin className='h-3 mt-0.5 -mr-1' />
              <span className='text-nowrap'>{item.location??"location"}</span>
            </div>
          </div>

          <div className="flex items-center justify-between w-full text-[10px] text-gray-600 dark:text-gray-400">
            <div className="flex items-center space-x-1">
              <Package size={10} className="text-gray-400 dark:text-gray-500" />
              <span className="truncate">{`${item.raw_material.quantity} ${item.raw_material.usage_metric}`}</span>
            </div>
            <div className="flex items-center space-x-1">
              <DollarSign size={10} className="text-gray-400 dark:text-gray-500" />
              <span>{item.cost} </span>
            </div>
          </div>

          <div className="w-full flex items-center space-x-1">
            <div className="w-full h-1 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
              <div
                className="h-full bg-blue-500 dark:bg-blue-600"
                style={{ width: `${item.available_percent}%` }}
              />
            </div>
            <span className="text-[8px] font-medium text-gray-500 dark:text-gray-400">{item.available_percent}%</span>
          </div>

          <div className='flex justify-between w-full text-[10px] text-gray-500 dark:text-gray-400'>
            <div className="flex items-center space-x-0.5 text-[8px] text-gray-500 dark:text-gray-400">
              <Calendar size={9} />
              <span className='text-[10px]'>{formatDate(item.expiry_at)}</span>
            </div>
            Scanned by : {item.scanned_by}
          </div>
        </div>
      )}
    </Draggable>
  );
};

