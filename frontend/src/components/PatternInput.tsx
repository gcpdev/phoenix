import React, { useState, useMemo } from 'react';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

interface PatternInputProps {
  pattern: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

export const PatternInput: React.FC<PatternInputProps> = ({ pattern, value, onChange, placeholder }) => {
  const [inputValue, setInputValue] = useState('');

  const { prefix, suffix } = useMemo(() => {
    const match = pattern.match(/^(.*?)(\(.*?\))(.*)$/);
    if (match) {
      return {
        prefix: match[1].replace(/\\/g, ''),
        suffix: match[3].replace(/\\/g, ''),
      };
    }
    return { prefix: '', suffix: '' };
  }, [pattern]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const variablePart = e.target.value;
    setInputValue(variablePart);
    onChange(`${prefix}${variablePart}${suffix}`);
  };

  return (
    <div className="flex items-center gap-2 p-2 border rounded-md bg-muted/50">
      {prefix && <Label className="font-mono text-muted-foreground">{prefix}</Label>}
      <Input
        value={inputValue}
        onChange={handleChange}
        className="flex-1 font-mono"
        placeholder={placeholder}
      />
      {suffix && <Label className="font-mono text-muted-foreground">{suffix}</Label>}
    </div>
  );
};
