import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight,
  Check,
  ChevronDown,
  ChevronRight,
  Heart,
  Moon,
  Palette,
  Plus,
  RotateCcw,
  Search,
  Shirt,
  Sparkles,
  Sun,
  Upload,
  UserRound,
  X,
} from 'lucide-react';
import MannequinScene from '../features/mannequin/MannequinScene.jsx';
import { analyzeColorimetry } from '../services/api.js';

const SECTIONS = [
  { id: 'studio', label: 'Studio', icon: Sparkles },
  { id: 'closet', label: 'My closet', icon: Shirt },
  { id: 'colors', label: 'Your colors', icon: Palette },
  { id: 'profile', label: 'Your profile', icon: UserRound },
];

const CATEGORIES = ['All', 'Tops', 'Bottoms', 'Outerwear', 'Shoes', 'Accessories'];

const SEED_WARDROBE = [
  { id: 'chocolate-blazer', name: 'Chocolate blazer', detail: 'Outerwear · Relaxed fit', category: 'Outerwear', kind: 'blazer', type: 'shirt', color: '#765746', colorTone: 'Warm', seasons: ['Autumn', 'Winter'], styles: ['Classic', 'Relaxed'] },
  { id: 'wide-leg-trouser', name: 'Wide-leg trouser', detail: 'Bottoms · Regular fit', category: 'Bottoms', kind: 'trousers', type: 'pants', color: '#c4b8a5', colorTone: 'Neutral', seasons: ['Autumn', 'Spring'], styles: ['Classic', 'Relaxed'] },
  { id: 'everyday-knit', name: 'Everyday knit', detail: 'Tops · Relaxed fit', category: 'Tops', kind: 'knit', type: 'shirt', color: '#9b9b72', colorTone: 'Warm', seasons: ['Autumn', 'Spring'], styles: ['Relaxed', 'Minimal'] },
  { id: 'leather-loafers', name: 'Leather loafers', detail: 'Shoes · Size 38', category: 'Shoes', kind: 'loafers', type: 'shoes', color: '#654632', colorTone: 'Warm', seasons: ['Autumn', 'Winter'], styles: ['Classic'] },
  { id: 'ivory-shirt', name: 'Warm white shirt', detail: 'Tops · Relaxed fit', category: 'Tops', kind: 'shirt', type: 'shirt', color: '#e8dfce', colorTone: 'Neutral', seasons: ['Spring', 'Autumn'], styles: ['Classic', 'Minimal'] },
  { id: 'olive-trouser', name: 'Olive trousers', detail: 'Bottoms · Regular fit', category: 'Bottoms', kind: 'trousers', type: 'pants', color: '#727b51', colorTone: 'Warm', seasons: ['Autumn', 'Spring'], styles: ['Relaxed', 'Classic'] },
  { id: 'soft-blue-knit', name: 'Soft blue knit', detail: 'Tops · Regular fit', category: 'Tops', kind: 'knit', type: 'shirt', color: '#8094a0', colorTone: 'Cool', seasons: ['Summer', 'Winter'], styles: ['Minimal', 'Relaxed'] },
  { id: 'gold-earrings', name: 'Gold hoops', detail: 'Accessories · One size', category: 'Accessories', kind: 'earrings', type: 'accessory', color: '#b88e4e', colorTone: 'Warm', seasons: ['Autumn', 'Spring'], styles: ['Classic'] },
  { id: 'soft-cap', name: 'Soft cap', detail: 'Accessories · One size', category: 'Accessories', kind: 'hat', type: 'hat', color: '#4d5140', colorTone: 'Neutral', seasons: ['Autumn', 'Winter'], styles: ['Minimal', 'Relaxed'] },
];

const SAVED_LOOKS = [
  {
    id: 'city-neutrals',
    title: 'City neutrals',
    detail: 'Work · 3 pieces',
    pieces: { shirt: 'chocolate-blazer', pants: 'wide-leg-trouser', shoes: 'leather-loafers' },
    colors: ['#765746', '#c4b8a5', '#654632'],
  },
  {
    id: 'olive-edit',
    title: 'The olive edit',
    detail: 'Weekend · 3 pieces',
    pieces: { shirt: 'everyday-knit', pants: 'olive-trouser', shoes: 'leather-loafers' },
    colors: ['#9b9b72', '#727b51', '#654632'],
  },
];

const DEFAULT_MEASUREMENTS = {
  height: 168,
  weight: 61,
  chest: 86,
  waist: 68,
  hips: 94,
  shoulders: 39,
  bodyFat: 24,
  muscle: 34,
  complexion: 52,
};

const BEST_COLORS = [
  { name: 'Moss', hex: '#747c4d' },
  { name: 'Espresso', hex: '#493b34' },
  { name: 'Terracotta', hex: '#bb6949' },
  { name: 'Caramel', hex: '#bd8c57' },
  { name: 'Warm ivory', hex: '#e9dfc9' },
  { name: 'Petrol', hex: '#496b68' },
];

const AVOID_COLORS = [
  { name: 'Icy pink', hex: '#e6ced2' },
  { name: 'Cool grey', hex: '#b5b7b9' },
  { name: 'Lilac', hex: '#c8c0d3' },
  { name: 'Optic white', hex: '#f5f5f2' },
];

const SEASON_PALETTES = {
  Otoño: BEST_COLORS,
  Primavera: [
    { name: 'Peach', hex: '#e9a47f' },
    { name: 'Coral', hex: '#e87662' },
    { name: 'Warm ivory', hex: '#f0e2c7' },
    { name: 'Apple green', hex: '#93a75e' },
    { name: 'Aqua', hex: '#70b5ad' },
    { name: 'Camel', hex: '#b58a5d' },
  ],
  Invierno: [
    { name: 'Black', hex: '#292b30' },
    { name: 'Pure white', hex: '#f8f8f6' },
    { name: 'Cherry', hex: '#a73549' },
    { name: 'Royal blue', hex: '#365ca1' },
    { name: 'Emerald', hex: '#286b57' },
    { name: 'Icy lilac', hex: '#c8c6df' },
  ],
  Verano: [
    { name: 'Dusty rose', hex: '#bd8791' },
    { name: 'Soft blue', hex: '#9eb6c4' },
    { name: 'Lavender', hex: '#b7abc9' },
    { name: 'Pearl grey', hex: '#c1c2bf' },
    { name: 'Mauve', hex: '#927f91' },
    { name: 'Soft sage', hex: '#9ca58e' },
  ],
};

const SEASON_AVOIDS = {
  Otoño: AVOID_COLORS,
  Primavera: [
    { name: 'Charcoal', hex: '#4b4d50' },
    { name: 'Burgundy', hex: '#5d2531' },
    { name: 'Icy blue', hex: '#c6d4df' },
    { name: 'Cool grey', hex: '#aeb2b6' },
  ],
  Invierno: [
    { name: 'Rust', hex: '#a65838' },
    { name: 'Mustard', hex: '#b79443' },
    { name: 'Warm beige', hex: '#c4aa8d' },
    { name: 'Olive', hex: '#77794d' },
  ],
  Verano: [
    { name: 'Orange', hex: '#d46b3a' },
    { name: 'Golden yellow', hex: '#d1a329' },
    { name: 'Black', hex: '#292b30' },
    { name: 'Bright coral', hex: '#ed635a' },
  ],
};

const SEASON_LABELS = {
  Otoño: 'Deep Autumn',
  Primavera: 'Warm Spring',
  Invierno: 'Cool Winter',
  Verano: 'Soft Summer',
};

const SEASON_DESCRIPTIONS = {
  Otoño: 'Warm, rich tones bring out your natural depth and warmth.',
  Primavera: 'Bright, warm shades bring light and energy to your look.',
  Invierno: 'Cool, high-contrast colors make your features stand out.',
  Verano: 'Soft, cool shades complement your natural coloring.',
};

function getDisplaySeason(season) {
  return SEASON_LABELS[season] || season || 'Deep Autumn';
}

function GarmentArt({ item }) {
  if (item.image) {
    return <img className="garment-photo" src={item.image} alt="" />;
  }

  return (
    <svg className={`garment-illustration garment-${item.kind}`} viewBox="0 0 160 150" role="img" aria-label={item.name}>
      <ellipse cx="80" cy="135" rx="47" ry="7" fill="#22251f" opacity=".08" />
      {item.kind === 'blazer' && (
        <g>
          <path d="M56 25 68 18h24l12 7 22 17-11 20-12-8 7 69H50l7-69-12 8-11-20z" fill={item.color} />
          <path d="m68 18 12 27 12-27-12-7z" fill="#e6ddcd" />
          <path d="m68 18 12 27-9 13-12-28M92 18 80 45l9 13 12-28" fill="none" stroke="#382c25" strokeWidth="2" opacity=".62" />
          <path d="M80 47v71M60 72h13" fill="none" stroke="#f1e8dc" strokeWidth="1.5" opacity=".55" />
          <circle cx="87" cy="73" r="1.5" fill="#eadfcf" />
          <circle cx="87" cy="84" r="1.5" fill="#eadfcf" />
        </g>
      )}
      {item.kind === 'trousers' && (
        <g>
          <path d="M48 22h64l-4 44-4 60H80l-5-51-6 51H46l-2-60z" fill={item.color} />
          <path d="M48 31h63M76 25l4 50" fill="none" stroke="#51483e" strokeWidth="2" opacity=".55" />
          <path d="M49 65h20M90 65h17" fill="none" stroke="#f0e9dd" strokeWidth="1.5" opacity=".6" />
        </g>
      )}
      {item.kind === 'knit' && (
        <g>
          <path d="m57 28 15-10h16l15 10 20 17-12 17-12-8 5 62H56l5-62-12 8-12-17z" fill={item.color} />
          <path d="M72 18c0 11 16 11 16 0M80 31v82" fill="none" stroke="#ece7d9" strokeWidth="2" opacity=".65" />
          <path d="M58 97h45" stroke="#43483a" strokeWidth="2" opacity=".25" />
        </g>
      )}
      {item.kind === 'shirt' && (
        <g>
          <path d="m58 27 14-9h16l14 9 20 17-12 17-12-8 5 62H57l5-62-12 8-12-17z" fill={item.color} />
          <path d="m72 18 8 15 8-15M80 33v79" fill="none" stroke="#867c6d" strokeWidth="2" opacity=".6" />
          <circle cx="84" cy="53" r="1.5" fill="#70685e" />
          <circle cx="84" cy="66" r="1.5" fill="#70685e" />
        </g>
      )}
      {item.kind === 'loafers' && (
        <g>
          <path d="M30 90c15 0 27-16 37-24l22 4 15 24c8 2 17 6 22 14l-2 10H34c-8 0-13-5-13-12 0-7 3-13 9-16z" fill={item.color} />
          <path d="M34 111h89M62 78l13 11M83 76l11 15" fill="none" stroke="#ead7bd" strokeWidth="3" strokeLinecap="round" />
        </g>
      )}
      {item.kind === 'earrings' && (
        <g fill="none" stroke={item.color} strokeWidth="8">
          <circle cx="61" cy="70" r="20" />
          <circle cx="99" cy="70" r="20" />
          <path d="M61 42v8M99 42v8" strokeWidth="5" />
        </g>
      )}
      {item.kind === 'hat' && (
        <g>
          <path d="M45 77c4-26 19-43 39-43s35 17 39 43l-2 10H45z" fill={item.color} />
          <path d="M30 86c10-8 35-12 55-12 24 0 44 5 48 13-9 10-29 15-53 15-22 0-40-5-50-16z" fill={item.color} />
          <path d="M49 82h69" stroke="#f0e9dc" strokeWidth="3" opacity=".35" />
        </g>
      )}
    </svg>
  );
}

function GarmentCard({ item, selected, onClick, closetMode = false }) {
  return (
    <button
      className={`garment-card${selected ? ' is-selected' : ''}${closetMode ? ' closet-garment-card' : ''}`}
      type="button"
      onClick={onClick}
      aria-pressed={selected}
    >
      <span className="garment-card-art">
        <GarmentArt item={item} />
        {item.tag && <span className="garment-tag">{item.tag}</span>}
        {selected && <span className="garment-check"><Check size={14} strokeWidth={2.5} /></span>}
        {!selected && closetMode && (
          <span className="garment-favorite" aria-hidden="true"><Heart size={15} /></span>
        )}
      </span>
      <span className="garment-card-copy">
        <span className="garment-card-name">{item.name}</span>
        <span className="garment-card-detail">{closetMode ? item.detail : item.category}</span>
      </span>
    </button>
  );
}

function FilterSelect({ label, value, options, onChange }) {
  const [isOpen, setIsOpen] = useState(false);
  const selectRef = useRef(null);
  const triggerRef = useRef(null);
  const optionRefs = useRef([]);
  const selectedIndex = Math.max(options.indexOf(value), 0);

  useEffect(() => {
    if (!isOpen) return undefined;

    function closeOnOutsideClick(event) {
      if (!selectRef.current?.contains(event.target)) setIsOpen(false);
    }

    document.addEventListener('pointerdown', closeOnOutsideClick);
    return () => document.removeEventListener('pointerdown', closeOnOutsideClick);
  }, [isOpen]);

  function focusOption(index) {
    requestAnimationFrame(() => optionRefs.current[index]?.focus());
  }

  function handleTriggerKeyDown(event) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    setIsOpen(true);
    focusOption(selectedIndex);
  }

  function handleOptionKeyDown(event, index) {
    if (event.key === 'Escape') {
      event.preventDefault();
      setIsOpen(false);
      triggerRef.current?.focus();
      return;
    }

    const nextIndex = event.key === 'ArrowDown'
      ? (index + 1) % options.length
      : event.key === 'ArrowUp'
        ? (index - 1 + options.length) % options.length
        : event.key === 'Home'
          ? 0
          : event.key === 'End'
            ? options.length - 1
            : null;

    if (nextIndex === null) return;
    event.preventDefault();
    focusOption(nextIndex);
  }

  return (
    <div
      className="filter-select"
      ref={selectRef}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setIsOpen(false);
      }}
    >
      <button
        ref={triggerRef}
        className="filter-select-trigger"
        type="button"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((open) => !open)}
        onKeyDown={handleTriggerKeyDown}
      >
        <span>{value}</span>
        <ChevronDown size={14} aria-hidden="true" />
      </button>
      {isOpen && (
        <div className="filter-select-menu" role="listbox" aria-label={label}>
          {options.map((option, index) => (
            <button
              key={option}
              ref={(element) => { optionRefs.current[index] = element; }}
              className="filter-select-option"
              type="button"
              role="option"
              aria-selected={value === option}
              onClick={() => {
                onChange(option);
                setIsOpen(false);
                triggerRef.current?.focus();
              }}
              onKeyDown={(event) => handleOptionKeyDown(event, index)}
            >
              <span>{option}</span>
              {value === option && <Check size={13} aria-hidden="true" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function ProfileAvatar({ photo, name }) {
  return (
    <div className="profile-avatar" aria-label={`${name}'s profile photo`}>
      {photo ? (
        <img src={photo} alt="" />
      ) : (
        <span className="avatar-illustration" aria-hidden="true">
          <span className="avatar-hair" />
          <span className="avatar-face" />
          <span className="avatar-neck" />
          <span className="avatar-shirt" />
        </span>
      )}
      <span className="avatar-status" />
    </div>
  );
}

function SavedLookCard({ look, onClick }) {
  return (
    <button className="saved-look-card" type="button" onClick={onClick}>
      <span className="saved-look-art">
        <span className="saved-look-person">
          {look.colors.map((color) => <span key={color} style={{ backgroundColor: color }} />)}
        </span>
        <span className="saved-look-heart"><Heart size={15} /></span>
      </span>
      <span className="saved-look-copy">
        <span className="saved-look-title">{look.title}</span>
        <span className="saved-look-detail">{look.detail}</span>
      </span>
      <ChevronRight className="saved-look-arrow" size={17} />
    </button>
  );
}

export default function Main() {
  const [activeSection, setActiveSection] = useState('studio');
  const [isDarkMode, setIsDarkMode] = useState(() => localStorage.getItem('ondressme-theme') === 'dark');
  const [wardrobe, setWardrobe] = useState(SEED_WARDROBE);
  const [selectedIds, setSelectedIds] = useState(SAVED_LOOKS[0].pieces);
  const [savedLooks, setSavedLooks] = useState(SAVED_LOOKS);
  const [activeCategory, setActiveCategory] = useState('All');
  const [colorFilter, setColorFilter] = useState('Color');
  const [seasonFilter, setSeasonFilter] = useState('Season');
  const [styleFilter, setStyleFilter] = useState('Style');
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [lightingMode, setLightingMode] = useState('neutral');
  const [lightingPickerOpen, setLightingPickerOpen] = useState(false);
  const [mannequinResetKey, setMannequinResetKey] = useState(0);
  const [selectedPaletteColor, setSelectedPaletteColor] = useState('Moss');
  const [profile, setProfile] = useState({ name: 'Maya Chen', fit: 'Relaxed', style: 'Quiet luxury' });
  const [measurements, setMeasurements] = useState(DEFAULT_MEASUREMENTS);
  const [profilePhoto, setProfilePhoto] = useState(null);
  const [profileEditorOpen, setProfileEditorOpen] = useState(false);
  const [profileDraft, setProfileDraft] = useState(null);
  const [profileError, setProfileError] = useState('');
  const [analysisResult, setAnalysisResult] = useState(null);
  const [analysisPhoto, setAnalysisPhoto] = useState(null);
  const [analysisError, setAnalysisError] = useState('');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [closetNotice, setClosetNotice] = useState('');
  const [savedNotice, setSavedNotice] = useState('');
  const uploadInputRef = useRef(null);
  const colorInputRef = useRef(null);
  const profilePhotoInputRef = useRef(null);
  const closetGridRef = useRef(null);
  const objectUrlsRef = useRef(new Set());
  const lightingControlRef = useRef(null);
  const lightingTriggerRef = useRef(null);
  const lightingHoldTimerRef = useRef(null);

  useEffect(() => {
    document.documentElement.dataset.theme = isDarkMode ? 'dark' : 'light';
    localStorage.setItem('ondressme-theme', isDarkMode ? 'dark' : 'light');
  }, [isDarkMode]);

  useEffect(() => () => {
    if (lightingHoldTimerRef.current) clearTimeout(lightingHoldTimerRef.current);
    objectUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
  }, []);

  useEffect(() => {
    if (!lightingPickerOpen) return undefined;

    function closePickerOnOutsideClick(event) {
      if (!lightingControlRef.current?.contains(event.target)) {
        setLightingPickerOpen(false);
      }
    }

    function closePickerOnEscape(event) {
      if (event.key === 'Escape') {
        setLightingPickerOpen(false);
        lightingTriggerRef.current?.focus();
      }
    }

    document.addEventListener('pointerdown', closePickerOnOutsideClick);
    document.addEventListener('keydown', closePickerOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closePickerOnOutsideClick);
      document.removeEventListener('keydown', closePickerOnEscape);
    };
  }, [lightingPickerOpen]);

  const selectedGarments = useMemo(() => ({
    shirt: wardrobe.find((item) => item.id === selectedIds.shirt),
    pants: wardrobe.find((item) => item.id === selectedIds.pants),
    shoes: wardrobe.find((item) => item.id === selectedIds.shoes),
    accessory: wardrobe.find((item) => item.id === selectedIds.accessory),
    hat: wardrobe.find((item) => item.id === selectedIds.hat),
  }), [wardrobe, selectedIds]);

  const filteredWardrobe = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return wardrobe.filter((item) => {
      const matchesCategory = activeCategory === 'All' || item.category === activeCategory;
      const matchesSearch = !query || `${item.name} ${item.detail}`.toLowerCase().includes(query);
      const matchesColor = colorFilter === 'Color' || item.colorTone === colorFilter;
      const matchesSeason = seasonFilter === 'Season' || item.seasons?.includes(seasonFilter);
      const matchesStyle = styleFilter === 'Style' || item.styles?.includes(styleFilter);
      return matchesCategory && matchesSearch && matchesColor && matchesSeason && matchesStyle;
    });
  }, [activeCategory, colorFilter, searchQuery, seasonFilter, styleFilter, wardrobe]);

  const seasonName = getDisplaySeason(analysisResult?.season);
  const activePalette = SEASON_PALETTES[analysisResult?.season] || BEST_COLORS;
  const activeAvoidColors = SEASON_AVOIDS[analysisResult?.season] || AVOID_COLORS;
  const activePaletteColor = activePalette.some((color) => color.name === selectedPaletteColor)
    ? selectedPaletteColor
    : activePalette[0].name;
  const undertoneLabel = analysisResult?.undertone === 'Cálido'
    ? 'Warm undertone'
    : analysisResult?.undertone === 'Frío'
      ? 'Cool undertone'
      : analysisResult?.undertone || 'Warm undertone';
  const contrastLabel = analysisResult?.contrast === 'Alto'
    ? 'Deep contrast'
    : analysisResult?.contrast === 'Suave / Bajo'
      ? 'Soft contrast'
      : analysisResult?.contrast || 'Deep contrast';

  function navigateTo(section) {
    setActiveSection(section);
    setClosetNotice('');
    setSavedNotice('');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function selectGarment(item) {
    if (!item.type) return;
    setSelectedIds((current) => ({ ...current, [item.type]: item.id }));
    setSavedNotice('');
  }

  function startLightingHold() {
    if (lightingHoldTimerRef.current) clearTimeout(lightingHoldTimerRef.current);
    lightingHoldTimerRef.current = setTimeout(() => {
      setLightingPickerOpen(true);
      lightingHoldTimerRef.current = null;
    }, 450);
  }

  function cancelLightingHold() {
    if (!lightingHoldTimerRef.current) return;
    clearTimeout(lightingHoldTimerRef.current);
    lightingHoldTimerRef.current = null;
  }

  function resetWardrobeFilters() {
    setActiveCategory('All');
    setColorFilter('Color');
    setSeasonFilter('Season');
    setStyleFilter('Style');
    setSearchQuery('');
  }

  function applySavedLook(look) {
    resetWardrobeFilters();
    setSelectedIds(look.pieces);
    navigateTo('studio');
  }

  function saveCurrentLook() {
    const look = {
      id: `saved-${Date.now()}`,
      title: 'Studio look',
      detail: 'Just now · Personal edit',
      pieces: { ...selectedIds },
      colors: [
        selectedGarments.shirt?.color || '#765746',
        selectedGarments.pants?.color || '#c4b8a5',
        selectedGarments.shoes?.color || '#654632',
      ],
    };
    setSavedLooks((current) => [look, ...current]);
    setSavedNotice('Look saved to your profile.');
  }

  function openProfileEditor() {
    setProfileDraft({
      name: profile.name,
      fit: profile.fit,
      style: profile.style,
      height: measurements.height,
      weight: measurements.weight,
      chest: measurements.chest,
      waist: measurements.waist,
      hips: measurements.hips,
    });
    setProfileError('');
    setProfileEditorOpen(true);
  }

  function saveProfile(event) {
    event.preventDefault();
    const name = profileDraft.name.trim();
    const nextMeasurements = {
      ...measurements,
      height: Number(profileDraft.height),
      weight: Number(profileDraft.weight),
      chest: Number(profileDraft.chest),
      waist: Number(profileDraft.waist),
      hips: Number(profileDraft.hips),
    };
    if (!name) {
      setProfileError('Please enter your name.');
      return;
    }
    if (Object.values(nextMeasurements).some((value) => !Number.isFinite(value) || value <= 0)) {
      setProfileError('Enter a valid value for each measurement.');
      return;
    }
    setProfile({ name, fit: profileDraft.fit, style: profileDraft.style });
    setMeasurements(nextMeasurements);
    setProfileEditorOpen(false);
  }

  function handlePhotoUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setClosetNotice('Choose an image file to add an item.');
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setClosetNotice('Choose an image smaller than 15 MB.');
      return;
    }
    resetWardrobeFilters();
    const image = URL.createObjectURL(file);
    objectUrlsRef.current.add(image);
    const item = {
      id: `upload-${Date.now()}`,
      name: file.name.replace(/\.[^/.]+$/, '').replace(/[-_]/g, ' ') || 'New item',
      detail: 'Tops · New to your closet',
      category: 'Tops',
      kind: 'photo',
      type: 'shirt',
      color: '#8e8d77',
      colorTone: 'Neutral',
      seasons: ['Autumn', 'Spring', 'Summer', 'Winter'],
      styles: ['Classic', 'Relaxed', 'Minimal'],
      image,
      tag: 'NEW',
    };
    setWardrobe((current) => [item, ...current]);
    setActiveCategory('All');
    setClosetNotice('Photo added to your closet. Garment-to-3D conversion is not available yet.');
  }

  async function handleColorAnalysisUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setAnalysisError('Choose an image file to analyze.');
      return;
    }
    const image = URL.createObjectURL(file);
    objectUrlsRef.current.add(image);
    setAnalysisPhoto(image);
    setAnalysisError('');
    setIsAnalyzing(true);

    try {
      const result = await analyzeColorimetry(file, 'maya-chen');
      setAnalysisResult(result);
    } catch (error) {
      setAnalysisError(error instanceof Error ? error.message : 'Could not connect to the color analysis service.');
    } finally {
      setIsAnalyzing(false);
    }
  }

  function handleProfilePhotoUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setProfileError('Choose an image file for your profile photo.');
      return;
    }
    const image = URL.createObjectURL(file);
    objectUrlsRef.current.add(image);
    setProfilePhoto(image);
  }

  function tryRecommendedLook() {
    resetWardrobeFilters();
    setSelectedIds((current) => ({
      ...current,
      shirt: 'everyday-knit',
      pants: 'olive-trouser',
      shoes: 'leather-loafers',
    }));
    navigateTo('studio');
  }

  function chooseItemFromColors() {
    resetWardrobeFilters();
    navigateTo('closet');
  }

  function renderPageHeading(title, description, trailing = null) {
    const headingId = `${title.toLowerCase().replace(/\s+/g, '-')}-heading`;
    return (
      <div className="page-heading">
        <div>
          <p className="eyebrow">ON DRESS ME · PERSONAL STYLE STUDIO</p>
          <p className="page-description">{description}</p>
        </div>
        {trailing}
      </div>
    );
  }

  function renderFilters() {
    return (
      <div className="filter-row">
        <FilterSelect label="Color filter" value={colorFilter} options={['Color', 'Warm', 'Cool', 'Neutral']} onChange={setColorFilter} />
        <FilterSelect label="Season filter" value={seasonFilter} options={['Season', 'Spring', 'Summer', 'Autumn', 'Winter']} onChange={setSeasonFilter} />
        <FilterSelect label="Style filter" value={styleFilter} options={['Style', 'Relaxed', 'Classic', 'Minimal']} onChange={setStyleFilter} />
      </div>
    );
  }

  function renderCategoryTabs() {
    return (
      <div className="category-tabs" role="tablist" aria-label="Wardrobe categories">
        {CATEGORIES.map((category) => (
          <button
            key={category}
            className={activeCategory === category ? 'category-tab is-active' : 'category-tab'}
            type="button"
            role="tab"
            aria-selected={activeCategory === category}
            onClick={() => setActiveCategory(category)}
          >
            {category}
          </button>
        ))}
      </div>
    );
  }

  function renderStudio() {
    const top = selectedGarments.shirt;
    const bottoms = selectedGarments.pants;
    const shoes = selectedGarments.shoes;

    return (
      <section className="page-content studio-page" aria-labelledby="studio-heading">
        {renderPageHeading('Studio')}
        <div className="studio-stage" data-lighting={lightingMode}>
          <div className="stage-topline">
            <button type="button" className="stage-help" aria-label="About the fitting room">
              <span>How it works</span>
              <span className="help-dot">?</span>
            </button>
          </div>
          <div className="stage-canvas">
            <MannequinScene
              key={mannequinResetKey}
              shirtColor={top?.color || '#765746'}
              pantsColor={bottoms?.color || '#c4b8a5'}
              shoesColor={shoes?.color || '#654632'}
              accessoryColor={selectedGarments.accessory?.color}
              hatColor={selectedGarments.hat?.color}
              bodyMetrics={measurements}
              lightingMode={lightingMode}
            />
          </div>
          <div className="stage-caption">
            <span>Drag to rotate</span>
          </div>
          <div className="stage-actions">
            <button className="stage-action-button" type="button" onClick={() => closetGridRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })}>
              <Shirt size={13} /> Outfits
            </button>
            <div className="lighting-control" ref={lightingControlRef}>
              <button
                className="stage-action-button"
                ref={lightingTriggerRef}
                type="button"
                aria-haspopup="menu"
                aria-expanded={lightingPickerOpen}
                aria-label="Lighting options"
                onPointerDown={startLightingHold}
                onPointerUp={cancelLightingHold}
                onPointerLeave={cancelLightingHold}
                onPointerCancel={cancelLightingHold}
                onContextMenu={(event) => event.preventDefault()}
                onClick={() => setLightingPickerOpen(true)}
              >
                <Sun size={13} /> Lighting
              </button>
              {lightingPickerOpen && (
                <div className="lighting-menu" role="menu" aria-label="Choose studio lighting">
                  {[
                    { id: 'warm', label: 'Warm' },
                    { id: 'cold', label: 'Cold' },
                    { id: 'neutral', label: 'Neutral' },
                  ].map((option, index) => (
                    <button
                      key={option.id}
                      className={`lighting-option is-${option.id}${lightingMode === option.id ? ' is-active' : ''}`}
                      type="button"
                      role="menuitemradio"
                      aria-checked={lightingMode === option.id}
                      aria-label={option.label}
                      title={option.label}
                      style={{ animationDelay: `${index * 45}ms` }}
                      onClick={() => {
                        setLightingMode(option.id);
                        setLightingPickerOpen(false);
                      }}
                    >
                      <span className="sr-only">{option.label}</span>
                      {lightingMode === option.id && <Check size={14} />}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <button className="stage-action-button" type="button" onClick={() => setMannequinResetKey((key) => key + 1)}>
              <RotateCcw size={13} /> Reset pose
            </button>
          </div>
        </div>

        <div className="studio-wardrobe" ref={closetGridRef}>
          <div className="section-heading">

          </div>
          {renderFilters()}
          {renderCategoryTabs()}
          <div className="studio-garment-grid">
            {filteredWardrobe.map((item) => (
              <GarmentCard
                key={item.id}
                item={item}
                selected={Object.values(selectedIds).includes(item.id)}
                onClick={() => selectGarment(item)}
              />
            ))}
            {filteredWardrobe.length === 0 && <p className="empty-state">No pieces match these filters.</p>}
          </div>
          <div className="studio-save-row">
            <span>{savedNotice || 'Mix pieces from your closet to create a look.'}</span>
            <button className="button button-dark button-small" type="button" onClick={saveCurrentLook}>
              <Heart size={15} /> Save look
            </button>
          </div>
        </div>
      </section>
    );
  }

  function renderCloset() {
    const trailing = (
      <button
        className="icon-button search-toggle"
        type="button"
        aria-label={searchOpen ? 'Close search' : 'Search closet'}
        onClick={() => {
          setSearchOpen((open) => !open);
          setSearchQuery('');
        }}
      >
        {searchOpen ? <X size={19} /> : <Search size={19} />}
      </button>
    );

    return (
      <section className="page-content closet-page" aria-labelledby="my-closet-heading">
        {renderPageHeading('My closet', trailing)}
        {searchOpen && (
          <label className="search-field">
            <Search size={17} />
            <input autoFocus type="search" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Search your closet" />
          </label>
        )}
		   <button className="button button-outline" type="button" onClick={() => navigateTo('studio')}>
            View in 3D <ArrowRight size={15} />
          </button>
        <div className="closet-overview">
          <div>
            <p className="eyebrow">YOUR COLLECTION</p>
            <h2>{wardrobe.length} pieces <span>·</span> {savedLooks.length} saved looks</h2>
          </div>
          <span className="closet-round-icon"><Shirt size={19} /></span>
        </div>
        {renderFilters()}
        {renderCategoryTabs()}
        <div className="closet-garment-grid">
          {filteredWardrobe.map((item) => (
            <GarmentCard
              key={item.id}
              item={item}
              selected={Object.values(selectedIds).includes(item.id)}
              closetMode
              onClick={() => selectGarment(item)}
            />
          ))}
          {filteredWardrobe.length === 0 && <p className="empty-state">No pieces match your search.</p>}
        </div>

        <div className="closet-actions">
          <div className="closet-action-copy">
            <span className="action-icon"><Sparkles size={17} /></span>
            <span><strong>Photo to 3D</strong><small>Bring a new piece into your closet</small></span>
          </div>
          <button className="button button-outline" type="button" onClick={() => uploadInputRef.current?.click()}>
            <Upload size={15} /> Choose photo
          </button>
          <input ref={uploadInputRef} className="sr-only" type="file" accept="image/*" onChange={handlePhotoUpload} />
        </div>
        <div className="closet-add-row">
          <button className="button button-dark" type="button" onClick={() => uploadInputRef.current?.click()}>
            <Plus size={16} /> Add item
          </button>
       
        </div>
        {closetNotice && <p className="inline-notice" role="status">{closetNotice}</p>}
      </section>
    );
  }

  function renderColors() {
    return (
      <section className="page-content colors-page" aria-labelledby="your-colors-heading">
        {renderPageHeading('Your colors', 'A palette that brings your natural coloring to life.')}
        <div className="season-card">
          <div className="season-card-copy">
            <span className="season-kicker"><Sparkles size={14} /> YOUR COLOR SEASON</span>
            <h2>{seasonName}</h2>
            <p>{analysisResult ? SEASON_DESCRIPTIONS[analysisResult.season] || analysisResult.description : 'Warm. Rich. Naturally you.'}</p>
            <div className="season-tags">
              <span>{undertoneLabel}</span>
              <span>{contrastLabel}</span>
            </div>
          </div>
          <div className="season-art" aria-hidden="true">
            <span className="season-orbit orbit-one" />
            <span className="season-orbit orbit-two" />
            <span className="season-orbit orbit-three" />
            <span className="season-sun" />
            <span className="season-leaf leaf-one" />
            <span className="season-leaf leaf-two" />
          </div>
        </div>

        <div className="palette-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">YOUR SIGNATURE SHADES</p>
              <h2>Colors that love you back</h2>
            </div>
            <span className="palette-note">Tap a shade to explore</span>
          </div>
          <div className="palette-grid">
            {activePalette.map((color) => (
              <button
                key={color.name}
                className={`palette-swatch${activePaletteColor === color.name ? ' is-selected' : ''}`}
                type="button"
                aria-pressed={activePaletteColor === color.name}
                onClick={() => setSelectedPaletteColor(color.name)}
              >
                <span className="swatch-circle" style={{ backgroundColor: color.hex }} />
                <span>{color.name}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="avoid-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">LESS HARMONIOUS</p>
              <h2>Shades to wear mindfully</h2>
            </div>
            <span className="avoid-mark">○</span>
          </div>
          <div className="avoid-swatches">
            {activeAvoidColors.map((color) => (
              <div className="avoid-swatch" key={color.name}>
                <span style={{ backgroundColor: color.hex }} />
                <small>{color.name}</small>
              </div>
            ))}
          </div>
        </div>

        <div className="color-recommendation">
          <div className="recommendation-art">
            <GarmentArt item={wardrobe.find((item) => item.id === 'everyday-knit')} />
            <span className="recommendation-check"><Check size={13} /></span>
          </div>
          <div className="recommendation-copy">
            <span className="eyebrow">A NATURAL MATCH</span>
            <h3>{activePaletteColor} is a natural match</h3>
            <p>Explore pieces and combinations that work with your color palette.</p>
            <button className="text-link" type="button" onClick={chooseItemFromColors}>Find in my closet <ArrowRight size={15} /></button>
          </div>
        </div>

        <div className="color-actions">
          <button className="button button-dark" type="button" onClick={tryRecommendedLook}>
            Try these in Studio <ArrowRight size={16} />
          </button>
          <button className="button button-outline" type="button" disabled={isAnalyzing} onClick={() => colorInputRef.current?.click()}>
            {isAnalyzing ? <span className="spinner" /> : <Upload size={15} />}
            {isAnalyzing ? 'Analyzing…' : 'Retake analysis'}
          </button>
          <input ref={colorInputRef} className="sr-only" type="file" accept="image/*" onChange={handleColorAnalysisUpload} />
        </div>
        {analysisPhoto && (
          <div className="analysis-photo">
            <img src={analysisPhoto} alt="Photo used for color analysis" />
            <span>{analysisResult ? `Latest result: ${seasonName}` : 'Photo selected for color analysis'}</span>
          </div>
        )}
        {analysisError && <p className="inline-notice error-notice" role="alert">{analysisError}</p>}
      </section>
    );
  }

  function renderProfile() {
    return (
      <section className="page-content profile-page" aria-labelledby="your-profile-heading">
        <div className="profile-hero-card">
          <div className="profile-identity">
            <ProfileAvatar photo={profilePhoto} name={profile.name} />
            <div className="profile-identity-copy">
              <span className="profile-membership">YOUR PERSONAL STYLE PROFILE</span>
              <h2>{profile.name}</h2>
              <p>Finding your fit, one look at a time.</p>
            </div>
          </div>
          <button className="button button-light" type="button" onClick={openProfileEditor}>Edit profile <ChevronRight size={15} /></button>
        </div>

        <div className="profile-content-grid">
          <article className="profile-panel body-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">MADE FOR YOUR SHAPE</p>
                <h2>Your fit profile</h2>
              </div>
              <button className="panel-icon-button" type="button" aria-label="Edit measurements" onClick={openProfileEditor}>
                <ChevronRight size={18} />
              </button>
            </div>
            <div className="measurement-list">
              <div><span>Height</span><strong>{measurements.height} <small>cm</small></strong></div>
              <div><span>Chest</span><strong>{measurements.chest} <small>cm</small></strong></div>
              <div><span>Waist</span><strong>{measurements.waist} <small>cm</small></strong></div>
              <div><span>Hips</span><strong>{measurements.hips} <small>cm</small></strong></div>
            </div>
            <div className="fit-note"><span className="fit-note-icon"><Check size={14} /></span><span>Your {profile.fit.toLowerCase()} fit is saved for outfit suggestions.</span></div>
            <button className="text-link" type="button" onClick={openProfileEditor}>Recalculate measurements <ArrowRight size={15} /></button>
          </article>

          <article className="profile-panel dna-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">YOUR STYLE DNA</p>
                <h2>The details that feel like you</h2>
              </div>
              <button className="panel-icon-button" type="button" aria-label="Edit style preferences" onClick={openProfileEditor}>
                <ChevronRight size={18} />
              </button>
            </div>
            <div className="style-tags">
              <span>{profile.style}</span>
              <span>{profile.fit} fit</span>
              <span>Warm neutrals</span>
              <span>Timeless layers</span>
            </div>
            <p className="dna-description">A considered wardrobe built around texture, natural tones and pieces that last.</p>
            <button className="text-link" type="button" onClick={openProfileEditor}>Refine your style <ArrowRight size={15} /></button>
          </article>
        </div>

        <div className="saved-looks-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">YOUR PERSONAL EDIT</p>
              <h2>Saved outfits <span className="saved-count">{savedLooks.length}</span></h2>
            </div>
            <button className="text-link" type="button" onClick={() => navigateTo('closet')}>My closet <ArrowRight size={15} /></button>
          </div>
          <div className="saved-look-grid">
            {savedLooks.slice(0, 4).map((look) => <SavedLookCard key={look.id} look={look} onClick={() => applySavedLook(look)} />)}
          </div>
        </div>

        <button className="color-profile-link" type="button" onClick={() => navigateTo('colors')}>
          <span className="color-link-icon"><Palette size={19} /></span>
          <span><strong>Your color recommendations</strong><small>{seasonName} · Explore your palette</small></span>
          <ChevronRight size={18} />
        </button>
      </section>
    );
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <button className="wordmark" type="button" onClick={() => navigateTo('studio')} aria-label="OnDressMe home">
          <img className="wordmark-image" src="/ondressme-logo2.png" alt="" />
          <span className="wordmark-name">OnDressMe</span>
        </button>
        <nav className="desktop-nav" aria-label="Main navigation">
          {SECTIONS.map(({ id, label, icon: Icon }) => (
            <button key={id} type="button" className={activeSection === id ? 'desktop-nav-item is-active' : 'desktop-nav-item'} onClick={() => navigateTo(id)}>
              <Icon size={16} /> {label}
            </button>
          ))}
        </nav>
        <button
          className="theme-toggle"
          type="button"
          onClick={() => setIsDarkMode((current) => !current)}
          aria-label={isDarkMode ? 'Switch to light mode' : 'Switch to dark mode'}
          aria-pressed={isDarkMode}
          title={isDarkMode ? 'Switch to light mode' : 'Switch to dark mode'}
        >
          {isDarkMode ? <Sun size={18} /> : <Moon size={18} />}
        </button>
        <button className="header-avatar-button" type="button" onClick={() => navigateTo('profile')} aria-label="Open your profile">
          <ProfileAvatar photo={profilePhoto} name={profile.name} />
        </button>
      </header>

      <main className="app-main">
        {activeSection === 'studio' && renderStudio()}
        {activeSection === 'closet' && renderCloset()}
        {activeSection === 'colors' && renderColors()}
        {activeSection === 'profile' && renderProfile()}
      </main>

      <nav className="mobile-nav" aria-label="Main navigation">
        {SECTIONS.map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" className={`mobile-nav-item${activeSection === id ? ' is-active' : ''}${id === 'profile' ? ' is-profile' : ''}`} onClick={() => navigateTo(id)} aria-current={activeSection === id ? 'page' : undefined}>
            <Icon size={20} strokeWidth={activeSection === id ? 2.2 : 1.7} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      {profileEditorOpen && profileDraft && (
        <div className="dialog-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setProfileEditorOpen(false);
        }}>
          <section className="profile-dialog" role="dialog" aria-modal="true" aria-labelledby="profile-dialog-title">
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">YOUR PERSONAL DETAILS</p>
                <h2 id="profile-dialog-title">Edit your profile</h2>
              </div>
              <button className="icon-button" type="button" onClick={() => setProfileEditorOpen(false)} aria-label="Close profile editor"><X size={19} /></button>
            </div>
            <form onSubmit={saveProfile}>
              <div className="dialog-photo-row">
                <ProfileAvatar photo={profilePhoto} name={profile.name} />
                <button className="text-link" type="button" onClick={() => profilePhotoInputRef.current?.click()}><Upload size={14} /> Change photo</button>
                <input ref={profilePhotoInputRef} className="sr-only" type="file" accept="image/*" onChange={handleProfilePhotoUpload} />
              </div>
              <label className="form-field">Name
                <input type="text" value={profileDraft.name} onChange={(event) => setProfileDraft({ ...profileDraft, name: event.target.value })} required />
              </label>
              <div className="form-section-label">Fit profile <span>Measurements in cm</span></div>
              <div className="measurement-fields">
                {[
                  ['height', 'Height'],
                  ['chest', 'Chest'],
                  ['waist', 'Waist'],
                  ['hips', 'Hips'],
                ].map(([key, label]) => (
                  <label className="form-field" key={key}>{label}
                    <input type="number" min="1" step="1" value={profileDraft[key]} onChange={(event) => setProfileDraft({ ...profileDraft, [key]: event.target.value })} required />
                  </label>
                ))}
              </div>
              <label className="form-field">Preferred fit
                <select value={profileDraft.fit} onChange={(event) => setProfileDraft({ ...profileDraft, fit: event.target.value })}>
                  <option>Relaxed</option><option>Classic</option><option>Tailored</option>
                </select>
              </label>
              <label className="form-field">Style
                <select value={profileDraft.style} onChange={(event) => setProfileDraft({ ...profileDraft, style: event.target.value })}>
                  <option>Quiet luxury</option><option>Modern classic</option><option>Creative minimal</option><option>Soft romantic</option>
                </select>
              </label>
              {profileError && <p className="inline-notice error-notice" role="alert">{profileError}</p>}
              <div className="dialog-actions">
                <button className="button button-outline" type="button" onClick={() => setProfileEditorOpen(false)}>Cancel</button>
                <button className="button button-dark" type="submit">Save changes <Check size={15} /></button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
