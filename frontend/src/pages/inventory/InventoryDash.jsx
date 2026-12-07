import React from 'react'

export const InventoryDash = () => {

  const branch = JSON.parse(localStorage.getItem('branch'));

  return (
    <div>{branch}</div>
  )
}