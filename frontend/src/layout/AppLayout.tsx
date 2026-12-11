import { useState, type ReactNode } from "react";
import { Link as RouterLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  AppBar, Autocomplete, Box, Divider, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText,
  ListSubheader, Menu, MenuItem, TextField, Toolbar, Tooltip, Typography,
} from "@mui/material";
import DashboardIcon from "@mui/icons-material/Dashboard";
import BusinessIcon from "@mui/icons-material/Business";
import ScaleIcon from "@mui/icons-material/Scale";
import PlaceIcon from "@mui/icons-material/Place";
import FitnessCenterIcon from "@mui/icons-material/FitnessCenter";
import EngineeringIcon from "@mui/icons-material/Engineering";
import EventIcon from "@mui/icons-material/Event";
import ScienceIcon from "@mui/icons-material/Science";
import DescriptionIcon from "@mui/icons-material/Description";
import AlarmIcon from "@mui/icons-material/Alarm";
import HistoryIcon from "@mui/icons-material/History";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import AdminPanelSettingsIcon from "@mui/icons-material/AdminPanelSettings";
import AccountCircleIcon from "@mui/icons-material/AccountCircle";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";

const DRAWER = 248;

interface NavItem { to: string; label: string; icon: ReactNode; perm?: string }

const SECTIONS: { title: string; items: NavItem[] }[] = [
  { title: "Operatività", items: [
    { to: "/", label: "Dashboard", icon: <DashboardIcon />, perm: "calibrations:read" },
    { to: "/interventions", label: "Interventi", icon: <EventIcon />, perm: "interventions:read" },
    { to: "/calibrations", label: "Tarature", icon: <ScienceIcon />, perm: "calibrations:read" },
    { to: "/reports", label: "Certificati", icon: <DescriptionIcon />, perm: "reports:read" },
    { to: "/deadlines", label: "Scadenzario", icon: <AlarmIcon />, perm: "instruments:read" },
  ] },
  { title: "Anagrafiche", items: [
    { to: "/customers", label: "Clienti", icon: <BusinessIcon />, perm: "customers:read" },
    { to: "/sites", label: "Sedi", icon: <PlaceIcon />, perm: "customers:read" },
    { to: "/instruments", label: "Strumenti", icon: <ScaleIcon />, perm: "instruments:read" },
    { to: "/masses", label: "Masse campione", icon: <FitnessCenterIcon />, perm: "masses:read" },
    { to: "/technicians", label: "Tecnici", icon: <EngineeringIcon />, perm: "technicians:read" },
  ] },
  { title: "Sistema", items: [
    { to: "/audit", label: "Audit trail", icon: <HistoryIcon />, perm: "audit:read" },
    { to: "/import", label: "Import dati", icon: <UploadFileIcon />, perm: "import:run" },
    { to: "/admin/users", label: "Utenti e ruoli", icon: <AdminPanelSettingsIcon />, perm: "users:manage" },
  ] },
];

interface SearchHit { id: string; label: string; kind: "customer" | "instrument" }

function GlobalSearch() {
  const [q, setQ] = useState("");
  const navigate = useNavigate();
  const { data } = useQuery({
    queryKey: ["search", q],
    queryFn: async () => (await api.get("/search", { params: { q } })).data,
    enabled: q.length >= 2,
  });
  const options: SearchHit[] = data
    ? [...data.customers.map((c: SearchHit) => ({ ...c, kind: "customer" })),
       ...data.instruments.map((i: SearchHit) => ({ ...i, kind: "instrument" }))]
    : [];
  return (
    <Autocomplete
      sx={{ width: 380, bgcolor: "rgba(255,255,255,.15)", borderRadius: 1 }}
      size="small" options={options} filterOptions={(x) => x}
      groupBy={(o) => (o.kind === "customer" ? "Clienti" : "Strumenti")}
      getOptionLabel={(o) => o.label}
      onInputChange={(_, v) => setQ(v)}
      onChange={(_, o) => o && navigate(o.kind === "customer" ? `/customers?q=${encodeURIComponent(o.label.split(" — ")[1] ?? "")}` : `/instruments?q=${encodeURIComponent(o.label.split("s/n ")[1] ?? "")}`)}
      renderInput={(p) => <TextField {...p} placeholder="Cerca clienti, matricole…" sx={{ input: { color: "white" } }} />}
    />
  );
}

export default function AppLayout() {
  const { user, can, logout } = useAuth();
  const { pathname } = useLocation();
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);

  return (
    <Box sx={{ display: "flex" }}>
      <AppBar position="fixed" sx={{ zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar sx={{ gap: 2 }}>
          <ScaleIcon />
          <Typography variant="h6" sx={{ flexGrow: 1 }}>MetroCal</Typography>
          {can("customers:read", "instruments:read") && <GlobalSearch />}
          <Tooltip title={user?.display_name ?? ""}>
            <IconButton color="inherit" onClick={(e) => setAnchor(e.currentTarget)}><AccountCircleIcon /></IconButton>
          </Tooltip>
          <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
            <MenuItem disabled>{user?.display_name} — {user?.roles.join(", ")}</MenuItem>
            <MenuItem onClick={logout}>Esci</MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>
      <Drawer variant="permanent" sx={{ width: DRAWER, [`& .MuiDrawer-paper`]: { width: DRAWER, boxSizing: "border-box" } }}>
        <Toolbar />
        {SECTIONS.map((s, i) => {
          const items = s.items.filter((it) => !it.perm || can(it.perm));
          if (!items.length) return null;
          return (
            <List key={s.title} dense subheader={<ListSubheader>{s.title}</ListSubheader>}>
              {i > 0 && <Divider sx={{ mb: 1 }} />}
              {items.map((it) => (
                <ListItemButton key={it.to} component={RouterLink} to={it.to}
                  selected={it.to === "/" ? pathname === "/" : pathname.startsWith(it.to)}>
                  <ListItemIcon sx={{ minWidth: 36 }}>{it.icon}</ListItemIcon>
                  <ListItemText primary={it.label} />
                </ListItemButton>
              ))}
            </List>
          );
        })}
      </Drawer>
      <Box component="main" sx={{ flexGrow: 1, p: 3, minWidth: 0 }}>
        <Toolbar />
        <Outlet />
      </Box>
    </Box>
  );
}
