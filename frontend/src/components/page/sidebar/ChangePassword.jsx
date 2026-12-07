

import { useState } from "react"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useToast } from "@/hooks/use-toast"
import { fetchData } from "@/hooks/FetchData"

export function ChangePasswordDialog({ open, onOpenChange }) {
  const [currentPassword, setCurrentPassword] = useState("")
  const [newPassword, setNewPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const { toast } = useToast()

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (newPassword !== confirmPassword) {
      toast({
        title: "Error",
        description: "New passwords do not match.",
        variant: "destructive",
      })
      return
    }

    try {
      const token = JSON.parse(localStorage.getItem('jwt'))
      const result = await fetchData("auth/change-password/", token, "PATCH", {
        current_password: currentPassword,
        new_password: newPassword,
      })
      // Changing the password revokes every existing token; keep this session alive
      if (result?.token) localStorage.setItem("jwt", JSON.stringify(result.token))
      toast({
        title: "Success !",
        description: "Password changed successfully.",
        variant: "success",
      })
      window.location.reload();
      onOpenChange(false)
    } catch (error) {
      toast({
        title: "Error !",
        description: "Failed to change password. Please try again.",
        variant: "destructive",
      })
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>Change Password</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="grid gap-4 py-4">
          <DialogDescription></DialogDescription>
          {/* Current Password */}
          <div className="grid gap-2 sm:grid-cols-2 items-center">
            <Label htmlFor="current-password" className="text-left sm:text-right">
              Current Password
            </Label>
            <Input
              id="current-password"
              type="password"
              className="w-full"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
          </div>

          {/* New Password */}
          <div className="grid gap-2 sm:grid-cols-2 items-center">
            <Label htmlFor="new-password" className="text-left sm:text-right">
              New Password
            </Label>
            <Input
              id="new-password"
              type="password"
              className="w-full"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>

          {/* Confirm Password */}
          <div className="grid gap-2 sm:grid-cols-2 items-center">
            <Label htmlFor="confirm-password" className="text-left sm:text-right">
              Confirm Password
            </Label>
            <Input
              id="confirm-password"
              type="password"
              className="w-full"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </div>
        </form>

        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => {onOpenChange(false);window.location.reload();}}>
            Cancel
          </Button>
          <Button type="submit" onClick={handleSubmit}>Change Password</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

