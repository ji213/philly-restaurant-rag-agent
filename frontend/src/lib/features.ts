import {
  Accessibility,
  Baby,
  Beer,
  Bike,
  CalendarCheck,
  Dog,
  ShoppingBag,
  Sun,
  Users,
  Wifi,
  Wine,
  type LucideIcon,
} from 'lucide-react'

// The Yelp feature flags worth showing, most useful first. Flags look like "OutdoorSeating",
// "TakeOut" or "WiFi_free" (built in backend/scripts/utils/data_transformers.py).
export interface FeatureInfo {
  flag: string
  label: string
  icon: LucideIcon
}

export const FEATURES: FeatureInfo[] = [
  { flag: 'OutdoorSeating', label: 'Outdoor seating', icon: Sun },
  { flag: 'TakeOut', label: 'Takeout', icon: ShoppingBag },
  { flag: 'GoodForGroups', label: 'Good for groups', icon: Users },
  { flag: 'Reservations', label: 'Takes reservations', icon: CalendarCheck },
  { flag: 'Delivery', label: 'Delivery', icon: Bike },
  { flag: 'Alcohol_full_bar', label: 'Full bar', icon: Wine },
  { flag: 'Alcohol_beer_and_wine', label: 'Beer & wine', icon: Beer },
  { flag: 'GoodForKids', label: 'Kid friendly', icon: Baby },
  { flag: 'WiFi_free', label: 'Free Wi-Fi', icon: Wifi },
  { flag: 'DogsAllowed', label: 'Dogs allowed', icon: Dog },
  { flag: 'WheelchairAccessible', label: 'Wheelchair accessible', icon: Accessibility },
]

// The known features a restaurant has, in FEATURES order; pass a limit for the compact card
export function knownFeatures(features: string[], limit?: number): FeatureInfo[] {
  const present = new Set(features)
  const known = FEATURES.filter((f) => present.has(f.flag))
  return limit === undefined ? known : known.slice(0, limit)
}
