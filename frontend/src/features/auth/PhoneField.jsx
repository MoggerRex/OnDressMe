import { useEffect, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';

// Teléfono con selector de país: la persona escoge su país y solo escribe su número.
// [código ISO, nombre, extensión]
const COUNTRIES = [
  ['MX', 'Mexico', '52'], ['US', 'United States', '1'], ['CA', 'Canada', '1'],
  ['AR', 'Argentina', '54'], ['AU', 'Australia', '61'], ['AT', 'Austria', '43'], ['BE', 'Belgium', '32'],
  ['BZ', 'Belize', '501'], ['BO', 'Bolivia', '591'], ['BR', 'Brazil', '55'], ['CL', 'Chile', '56'],
  ['CN', 'China', '86'], ['CO', 'Colombia', '57'], ['CR', 'Costa Rica', '506'], ['CU', 'Cuba', '53'],
  ['DK', 'Denmark', '45'], ['DO', 'Dominican Republic', '1'], ['EC', 'Ecuador', '593'], ['EG', 'Egypt', '20'],
  ['SV', 'El Salvador', '503'], ['FI', 'Finland', '358'], ['FR', 'France', '33'], ['DE', 'Germany', '49'],
  ['GR', 'Greece', '30'], ['GT', 'Guatemala', '502'], ['HN', 'Honduras', '504'], ['IN', 'India', '91'],
  ['ID', 'Indonesia', '62'], ['IE', 'Ireland', '353'], ['IL', 'Israel', '972'], ['IT', 'Italy', '39'],
  ['JP', 'Japan', '81'], ['MA', 'Morocco', '212'], ['NL', 'Netherlands', '31'], ['NZ', 'New Zealand', '64'],
  ['NI', 'Nicaragua', '505'], ['NG', 'Nigeria', '234'], ['NO', 'Norway', '47'], ['PA', 'Panama', '507'],
  ['PY', 'Paraguay', '595'], ['PE', 'Peru', '51'], ['PH', 'Philippines', '63'], ['PL', 'Poland', '48'],
  ['PT', 'Portugal', '351'], ['PR', 'Puerto Rico', '1'], ['RU', 'Russia', '7'], ['SA', 'Saudi Arabia', '966'],
  ['ZA', 'South Africa', '27'], ['KR', 'South Korea', '82'], ['ES', 'Spain', '34'], ['SE', 'Sweden', '46'],
  ['CH', 'Switzerland', '41'], ['TR', 'Turkey', '90'], ['UA', 'Ukraine', '380'],
  ['AE', 'United Arab Emirates', '971'], ['GB', 'United Kingdom', '44'], ['UY', 'Uruguay', '598'],
  ['VE', 'Venezuela', '58'],
];

// 'MX' -> 🇲🇽
const flag = (code) => String.fromCodePoint(...[...code].map((letter) => 0x1f1a5 + letter.charCodeAt(0)));

// Lo que se manda: extensión + número. Si escriben el número completo con "+", se respeta tal cual.
const fullNumber = (dial, number) => {
  if (!number.trim()) return '';
  return number.trim().startsWith('+') ? number.trim() : `+${dial}${number}`;
};

export default function PhoneField({ onChange }) {
  const [country, setCountry] = useState(COUNTRIES[0]);
  const [number, setNumber] = useState('');
  const [open, setOpen] = useState(false);
  const pickerRef = useRef(null);
  const [code, name, dial] = country;

  useEffect(() => {
    if (!open) return undefined;
    const close = (event) => {
      if (event.type === 'keydown' ? event.key === 'Escape' : !pickerRef.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', close);
    document.addEventListener('keydown', close);
    return () => {
      document.removeEventListener('pointerdown', close);
      document.removeEventListener('keydown', close);
    };
  }, [open]);

  function choose(next) {
    setCountry(next);
    setOpen(false);
    onChange(fullNumber(next[2], number));
  }

  return (
    <div className="auth-field">
      <label htmlFor="auth-phone">Phone number (WhatsApp)</label>
      <div className="phone-row">
        <div className="phone-picker" ref={pickerRef}>
          <button
            className="phone-country"
            type="button"
            aria-label={`Country code: ${name} +${dial}`}
            aria-expanded={open}
            onClick={() => setOpen((current) => !current)}
          >
            <span aria-hidden="true">{flag(code)}</span> +{dial} <ChevronDown size={13} />
          </button>
          {open && (
            <ul className="phone-menu" aria-label="Choose your country">
              {COUNTRIES.map((item) => (
                <li key={item[0]}>
                  <button type="button" aria-current={item[0] === code} onClick={() => choose(item)}>
                    <span aria-hidden="true">{flag(item[0])}</span>
                    <span>{item[1]}</span>
                    <small>+{item[2]}</small>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <input
          id="auth-phone"
          type="tel"
          autoComplete="tel-national"
          required
          value={number}
          onChange={(event) => {
            setNumber(event.target.value);
            onChange(fullNumber(dial, event.target.value));
          }}
          placeholder="55 1234 5678"
        />
      </div>
      <small className="auth-field-hint">Used as the WhatsApp contact on your marketplace listings.</small>
    </div>
  );
}
