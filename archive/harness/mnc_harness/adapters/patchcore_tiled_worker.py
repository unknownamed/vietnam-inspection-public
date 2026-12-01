"""Offline all-native-tile WR50 feature adapter. No eager PIL/NumPy/Torch import."""
from __future__ import annotations
import hashlib
from pathlib import Path
from .patchcore_worker import OfficialMathFeatures
from ..dfine_training import file_hash
from ..patchcore_tiled import TiledRecipe,native_tiles,patch_selection


class TiledFeatures(OfficialMathFeatures):
    def __init__(self,torch,torchvision,weights,device,*,recipe=TiledRecipe()):
        super().__init__(torch,torchvision,weights,device,recipe=recipe)
        self._cached_image=None;self._cached_identity=None

    def close(self):
        if self._cached_image is not None:self._cached_image.close()
        self._cached_image=None;self._cached_identity=None
        super().close()

    def _photo(self,row):
        from PIL import Image
        identity=(row['sample_id'],row['image_sha256'],row['decoded_pixel_sha256'],row['image_path'])
        if identity==self._cached_identity:return self._cached_image
        if self._cached_image is not None:self._cached_image.close()
        self._cached_image=None;self._cached_identity=None
        native_tiles(row['width'],row['height'],self.recipe)
        if file_hash(row['image_path'])!=row['image_sha256']:
            raise ValueError('patchcore_tiled_image_bytes_changed')
        with Image.open(row['image_path']) as source:image=source.convert('RGB')
        if image.size!=(row['width'],row['height']):raise ValueError('patchcore_tiled_image_shape_changed')
        actual=hashlib.sha256(f'RGB:{image.width}x{image.height}:'.encode()+image.tobytes()).hexdigest()
        if actual!=row['decoded_pixel_sha256']:raise ValueError('patchcore_tiled_image_pixels_changed')
        self._cached_image=image;self._cached_identity=identity
        return image

    def _tensor(self,image,tile):
        from PIL import Image
        import numpy as np
        crop=image.crop((tile.x,tile.y,tile.x+tile.width,tile.y+tile.height))
        resized=crop.resize((320,320),Image.Resampling.BILINEAR)
        data=np.asarray(resized,dtype=np.float32).copy()/255.0
        crop.close();resized.close()
        tensor=self.torch.from_numpy(data).permute(2,0,1).unsqueeze(0).to(self.device)
        mean=tensor.new_tensor([.485,.456,.406]).view(1,3,1,1)
        std=tensor.new_tensor([.229,.224,.225]).view(1,3,1,1)
        return (tensor-mean)/std

    def tiles(self,row):
        image=self._photo(row)
        for tile in native_tiles(row['width'],row['height'],self.recipe):
            yield tile,self._features(self._tensor(image,tile))

    def __call__(self,row):
        selected=[]
        for tile,value in self.tiles(row):
            indices=self.torch.tensor(patch_selection(row['sample_id'],tile.index,self.recipe),dtype=self.torch.long,device=self.device)
            selected.append(value.index_select(0,indices))
        output=self.torch.cat(selected,dim=0)
        if tuple(output.shape)!=(1600,1024):raise ValueError('patchcore_tiled_exact1600_sampled_features_required')
        return output

    def _features(self, tensor):
            t, r = self.torch, self.recipe
            with t.inference_mode():
                self.maps.clear(); self.model(tensor)
                patches = []
                for name in r.layers:
                    value = self.maps[name]; batch, channels, h, w = value.shape
                    block = t.nn.functional.unfold(value, r.patch_size, padding=r.patch_size // 2)
                    # [B,C,3,3,H,W]; align spatial patch positions before pooling.
                    block = block.reshape(batch, channels, r.patch_size, r.patch_size, h, w)
                    patches.append(block)
                target = patches[0].shape[-2:]
                aligned = []
                for block in patches:
                    batch, channels, kh, kw, h, w = block.shape
                    if (h, w) != tuple(target):
                        block = t.nn.functional.interpolate(block.reshape(-1, 1, h, w), size=target,
                                                           mode="bilinear", align_corners=False)
                        block = block.reshape(batch, channels, kh, kw, *target)
                    block = block.permute(0, 4, 5, 1, 2, 3).reshape(-1, 1, channels * kh * kw)
                    aligned.append(t.nn.functional.adaptive_avg_pool1d(block, r.pretrain_dimension).squeeze(1))
                value = t.stack(aligned, dim=1).reshape(-1, 1, len(aligned) * r.pretrain_dimension)
                value = t.nn.functional.adaptive_avg_pool1d(value, r.target_dimension).squeeze(1)
                if tuple(value.shape) != (1600, 1024) or not t.isfinite(value).all():
                    raise ValueError("patchcore_feature_shape_or_finite_changed")
                return value
