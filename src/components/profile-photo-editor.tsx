'use client';

import {useEffect, useState, type ChangeEvent} from 'react';
import {api} from '@/lib/api';
import {Button} from './ui/button';
import {useAuthSession} from './auth-session';

type ProfilePhoto = {profile_picture: string | null; profile_picture_set: boolean};

export function ProfilePhotoEditor({initialPicture}: {initialPicture?: string | null}) {
  const {refresh} = useAuthSession();
  const [picture, setPicture] = useState<string | null>(initialPicture || null);
  const [savedPicture, setSavedPicture] = useState<string | null>(initialPicture || null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api<ProfilePhoto>('/profile').then(profile => {
      if (active && profile.profile_picture_set) { setPicture(profile.profile_picture); setSavedPicture(profile.profile_picture); }
    }).catch(() => undefined);
    return () => { active = false; };
  }, []);

  async function choosePhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 1_000_000) {
      setError('Choose a PNG, JPEG or WebP image under 1 MB.');
      return;
    }
    setError('');
    const reader = new FileReader();
    reader.onload = () => { if (typeof reader.result === 'string') setPicture(reader.result); };
    reader.onerror = () => setError('Could not read this image.');
    reader.readAsDataURL(file);
  }

  async function save() {
    setBusy(true); setError('');
    try {
      const result = await api<ProfilePhoto>('/profile', {profile_picture: picture}, 'PUT');
      setPicture(result.profile_picture); setSavedPicture(result.profile_picture);
      await refresh();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not save the profile photo.'); }
    finally { setBusy(false); }
  }

  return <div className="profile-photo-editor">
    <div className="profile-photo-preview">{picture ? <img src={picture} alt="Profile"/> : <span aria-hidden="true">U</span>}</div>
    <div className="profile-photo-actions">
      <label className="profile-photo-upload">Choose photo<input type="file" accept="image/png,image/jpeg,image/webp" onChange={event=>void choosePhoto(event)}/></label>
      {picture && <button type="button" className="profile-photo-remove" onClick={()=>{setPicture(null);setError('');}}>Remove</button>}
      {picture !== savedPicture && <Button size="sm" disabled={busy} onClick={()=>void save()}>{busy?'Saving…':'Save photo'}</Button>}
    </div>
    {error && <p className="profile-photo-error" role="alert">{error}</p>}
  </div>;
}
