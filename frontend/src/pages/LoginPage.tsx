import { useState, type FormEvent } from "react";
import { Alert, Box, Button, Card, CardContent, Stack, TextField, Typography } from "@mui/material";
import ScaleIcon from "@mui/icons-material/Scale";
import { errorMessage } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try { await login(username, password); } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  };

  return (
    <Box sx={{ minHeight: "100vh", display: "grid", placeItems: "center", bgcolor: "primary.main" }}>
      <Card sx={{ width: 380 }}>
        <CardContent>
          <Stack component="form" spacing={2} onSubmit={submit}>
            <Stack direction="row" spacing={1} alignItems="center">
              <ScaleIcon color="primary" fontSize="large" />
              <Box>
                <Typography variant="h5">MetroCal</Typography>
                <Typography variant="body2" color="text.secondary">Gestione tarature strumenti di pesatura</Typography>
              </Box>
            </Stack>
            {error && <Alert severity="error">{error}</Alert>}
            <TextField label="Utente di dominio" autoFocus value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" />
            <TextField label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
            <Button type="submit" variant="contained" size="large" disabled={busy || !username}>Accedi</Button>
            <Typography variant="caption" color="text.secondary">Accesso con credenziali Active Directory.</Typography>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
