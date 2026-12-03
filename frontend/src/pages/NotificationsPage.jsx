/** @page NotificationsPage — In-application alert center with read status management. */
import React, { useEffect, useState } from "react";
import apiClient, { getApiErrorMessage } from "../api/client";
import AlertPanel from "../components/AlertPanel";
import DashboardLayout from "../components/DashboardLayout";
import LoadingState from "../components/LoadingState";
import NotificationPanel from "../components/NotificationPanel";

export default function NotificationsPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get("/notifications/?page_size=100");
      setItems(res.data.results || res.data || []);
    } catch (e) {
      setErr(getApiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
  }, []);

  const markRead = async (id) => {
    await apiClient.post(`/notifications/${id}/mark_read/`);
    loadNotifications();
  };

  const markAllRead = async () => {
    await apiClient.post("/notifications/mark_all_read/");
    loadNotifications();
  };

  return (
    <DashboardLayout title="Notifications & Alert Center" subtitle="Abnormal consumption alerts, peak demand warnings, and model updates">
      {err && <AlertPanel type="error" message={err} />}
      {loading ? <LoadingState /> : (
        <NotificationPanel notifications={items} onMarkRead={markRead} onMarkAllRead={markAllRead} />
      )}
    </DashboardLayout>
  );
}
