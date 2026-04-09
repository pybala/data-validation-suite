import React from 'react'
import { useNavigate } from 'react-router-dom'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import CardActionArea from '@mui/material/CardActionArea'
import Chip from '@mui/material/Chip'
import { SUITES } from '../suiteRegistry'

export default function LandingPage() {
  const navigate = useNavigate()

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        p: 4,
        background: 'linear-gradient(135deg, #0d1117 0%, #161b22 100%)',
      }}
    >
      <Typography variant="h3" fontWeight="bold" gutterBottom sx={{ color: '#4fc3f7' }}>
        Data Validator
      </Typography>
      <Typography variant="h6" color="text.secondary" sx={{ mb: 6, textAlign: 'center' }}>
        Select a validation suite to get started
      </Typography>

      <Box
        sx={{
          display: 'flex',
          gap: 4,
          flexWrap: 'wrap',
          justifyContent: 'center',
          maxWidth: 900,
        }}
      >
        {SUITES.map((suite) => {
        const Icon = suite.icon;

        return (
            <Card
            key={suite.id}
            sx={{
                width: 360,
                border: '1px solid',
                borderColor: 'divider',
                '&:hover': {
                borderColor: 'primary.main',
                boxShadow: '0 0 24px rgba(79,195,247,0.2)',
                },
                transition: 'all 0.2s ease',
            }}
            >
            <CardActionArea onClick={() => navigate(suite.route)} sx={{ p: 1 }}>
                <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 2 }}>
                    
                    {/* ✅ use it like a component */}
                    <Icon sx={{ fontSize: 56 }} />

                    <Box>
                    <Typography variant="h5" fontWeight="bold">
                        {suite.label}
                    </Typography>

                    {suite.subLabel && (
                        <Chip
                        label={suite.subLabel}
                        size="small"
                        color="secondary"
                        sx={{ mt: 0.5 }}
                        />
                    )}
                    </Box>
                </Box>

                <Typography variant="body2" color="text.secondary" sx={{ lineHeight: 1.6 }}>
                    {suite.description}
                </Typography>
                </CardContent>
            </CardActionArea>
            </Card>
        );
        })}
      </Box>
    </Box>
  )
}